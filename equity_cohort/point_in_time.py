"""Reproduce a weekly decision from the producer commit known before opening.

Only decision inputs are versioned here. The current feed still supplies the
execution prices, cash accrual, taxes, corporate actions and custody marks.
The strategy verifier and the order, tax and NAV prefix checks remain mandatory.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import re
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

# The only four proofs predating producer_commit were published together.
LEGACY_PUBLICATION = '60ee6b1009f04eb072eb7b8f9fa0089d31a1c312'
LEGACY_PRODUCER = 'e977943c5e719e0fb2372a7461bf42c77bb25b5c'
LEGACY_RUNNER = '615af4f7039f76964e68ce71646cc4ba4e80076f'
LEGACY_SOURCE = '0ff99b02fb0c86bad8011f5d2804094beb39384419a61ac886ccbc0e1bc5d0ff'
FORWARD = 'strict_shadow/v4_exact_source/forward/'


def require(value, message):
    if not value:
        raise ValueError(message)


def git_bytes(folder, *args):
    return subprocess.check_output(['git', '-C', str(folder), *args])


def identity(root, path, proof, runner_blob):
    rel = path.relative_to(root).as_posix()
    day = path.stem
    require(day == proof['decision_session'], 'DECISION_FILENAME_MISMATCH')
    changes = git_bytes(root, 'log', '--first-parent', '-2', '--format=%H', '--', rel).decode().splitlines()
    require(len(changes) == 1, 'WEEKLY_PROOF_UNPUBLISHED_OR_REWRITTEN')
    require(git_bytes(root, 'show', changes[0]+':'+rel) == path.read_bytes(), 'WEEKLY_PROOF_DIRTY')
    if day == '2026-12-31':
        require(changes[0] == LEGACY_PUBLICATION and proof.get('source_sha256',proof.get('shared_input_sha256')) == LEGACY_SOURCE,
                'LEGACY_PUBLICATION_MISMATCH')
        return LEGACY_PRODUCER, LEGACY_RUNNER
    commit = proof.get('producer_commit', '')
    require(re.fullmatch('[0-9a-f]{40}', commit), 'MISSING_PRODUCER_COMMIT')
    require(git_bytes(root, 'rev-parse', changes[0]+':equity_cohort/runner.py').decode().strip()
            == runner_blob, 'UNQUALIFIED_HISTORICAL_RUNNER')
    return commit, runner_blob


def load_archive(reference, commit, day, source_hash, shared):
    """Fetch only data at the frozen commit. Never import code from that tree."""
    require(re.fullmatch('[0-9a-f]{40}', commit), 'INVALID_PRODUCER_COMMIT')
    if subprocess.run(['git', '-C', str(reference), 'cat-file', '-e', commit+'^{commit}'],
                      stderr=subprocess.DEVNULL).returncode:
        subprocess.run(['git', '-C', str(reference), 'fetch', '--no-tags', '--depth=1',
                        '--filter=blob:none', 'origin', commit], check=True, timeout=180)
    published = git_bytes(reference, 'show', '-s', '--format=%cI', commit).decode().strip()
    status = json.loads(git_bytes(reference, 'show', commit+':'+FORWARD+'latest_status.json'))
    desc = status['shared_input']
    require(status['shared_input_status'] == 'PUBLISHED_LOSSLESS'
            and desc['lossless_roundtrip_verified'] is True
            and desc['decision_session'] == day and desc['sha256'] == source_hash,
            'HISTORICAL_PRODUCER_MISMATCH')
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        bundle = base / 'shared_inputs/latest.zip'
        bundle.parent.mkdir()
        bundle.write_bytes(git_bytes(reference, 'show', commit+':'+FORWARD+'shared_inputs/latest.zip'))
        inputs = shared.load(base, desc, dt.date.fromisoformat(day), desc['roster_sha256'])
    return inputs, dt.datetime.fromisoformat(published), dt.datetime.fromisoformat(desc['recorded_at_utc'])


@contextmanager
def globals_for(lm, fields):
    old = (lm.v1.TICKER_TO_SECTOR, lm.frozen.usa_cols, lm.frozen.region_strength)
    try:
        lm.v1.TICKER_TO_SECTOR, lm.frozen.usa_cols, lm.frozen.region_strength = fields
        yield
    finally:
        lm.v1.TICKER_TO_SECTOR, lm.frozen.usa_cols, lm.frozen.region_strength = old


class Archive:
    """One immutable market model per unique publication per process."""
    def __init__(self, root, reference, lm, core, runner_blob):
        self.root, self.reference, self.lm = root, reference, lm
        self.core, self.runner_blob = core, runner_blob
        self.initial = dict(lm.v1.TICKER_TO_SECTOR)
        self.cache = {}

    def prepare(self, path, stamp, rows, adapter, transform, *, top=None, positions=None):
        import pandas as pd
        p = json.loads(path.read_bytes())
        commit, blob = identity(self.root, path, p, self.runner_blob)
        day = path.stem
        execution = self.core.next_session(day)
        key = (commit, day, p['shared_input_sha256'] if top else p['source_sha256'])
        lm = self.lm
        if key not in self.cache:
            (v, frames, cash), published, observed = load_archive(
                self.reference, *key, self.core.shared_inputs)
            with globals_for(lm, (dict(self.initial), None, None)):
                base, meta = lm.build_model(v, dt.date.fromisoformat(day), frames, shared_cash_rate=cash)
                fields = (lm.v1.TICKER_TO_SECTOR, lm.frozen.usa_cols, lm.frozen.region_strength)
                self.cache[key] = (base, meta, fields, published, observed, v)
        base, meta, fields, published, observed, v = self.cache[key]
        recorded = p['first_recorded_at_utc'] if top else p['recorded_at_utc']
        require(observed <= published <= dt.datetime.fromisoformat(recorded),
                'ARCHIVE_NOT_AVAILABLE_AT_DECISION')
        with globals_for(lm, fields):
            # Structural adapters replace path_score or callbacks on the copy.
            model = copy.copy(base)
            model.bundle = dict(base.bundle)
            date = pd.Timestamp(day)
            if top:
                cfg = top.setup(model, v)
                pos = positions(rows, date)
                targets = top.choose_targets(model, cfg, date, pos)
                require(targets == p['targets'], 'SEALED_TOP5_TARGETS_CHANGED')
                tickers = set(pos) | {t['ticker'] for t in targets}
                exe, opens, ok = top.exchange_plan(date.date(), tickers, meta['ticker_to_market_symbol'],
                                                   dt.datetime.fromisoformat(recorded))
                require(ok and str(exe) == execution == p['execution_session']
                        and opens == p['candidate_exchange_opens'], 'SEALED_TOP5_MARKETS_CHANGED')
            else:
                model = transform(model)
                adapter.verify_proof(p, stamp, model, rows, day, execution, blob)
                require(adapter.opening_plan(model, meta, day, rows) == (execution, p['per_symbol']),
                        'SEALED_CANDIDATES_CHANGED')
            score = model.path_score.loc[date]
            valid = (model.eligible.loc[date] & model.membership.loc[date]).fillna(False)
            rank = score.where(valid).rank(ascending=False, method='min')
            choose, weights, _, _ = model.callbacks(None)
        def select(positions, cfg):
            with globals_for(lm, fields):
                return choose(date, score, rank, valid, positions, cfg)
        def allocate(relative, exposure, cfg):
            with globals_for(lm, fields):
                return weights(relative, exposure, cfg, decision_date=date)
        return SimpleNamespace(model=model, meta=meta, proof=p, producer=commit,
                               select=select, allocate=allocate, fields=fields)


def replay_model(model, sealed):
    """Use the exact original selection, sizing and risk state at each decision.
    The live simulator still owns execution, position changes and accounting.
    """
    if not sealed:
        return model
    out = copy.copy(model)
    for name in ('pr_regime', 'pr_t8', 'bear_floor'):
        series = getattr(model, name).copy()
        for date, original in sealed.items():
            series.at[date] = getattr(original.model, name).at[date]
        setattr(out, name, series)

    def callbacks(value):
        choose, weights, gate, audit = model.callbacks(value)
        def select(date, score, rank, eligible, positions, cfg):
            if date in sealed:
                return sealed[date].select(positions, cfg)
            return choose(date, score, rank, eligible, positions, cfg)
        def allocate(relative, exposure, cfg, decision_date=None):
            if decision_date in sealed:
                return sealed[decision_date].allocate(relative, exposure, cfg)
            return weights(relative, exposure, cfg, decision_date=decision_date)
        return select, allocate, gate, audit
    out.callbacks = callbacks
    return out


class DatedRisk:
    """Scoped to the simulator's private namespace. Never patch shared modules."""
    def __init__(self, original, sealed):
        self.original = original
        self.sealed = sealed

    def __getattr__(self, name):
        return getattr(self.original, name)

    def estimate_risky_volatility(self, date, tickers, close_eur, lookback):
        if date in self.sealed:
            close_eur = self.sealed[date].model.features.close_eur
        return self.original.estimate_risky_volatility(date, tickers, close_eur, lookback)
