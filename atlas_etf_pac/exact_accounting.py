"""Original V2.3 accounting reconstructed as a persistent per-session kernel.

Research-only reference adapter: inputs must explicitly select the historical
cash rate, historic stamp proxy, exact transition and same-close contribution.
No broker/ledger access. A live conditional-plan and publication-time policy
must be qualified separately before these semantics can be used prospectively.
"""
from __future__ import annotations
import copy,math

def seed(c):
    return {'core':{'cash':c['initial_eur']*c['core_fraction'],'units':0.,'basis':0.},
            'sat':{'cash':c['initial_eur']*c['satellite_fraction'],'units':0.,'basis':0.},
            'def_cash':0.,'def_units':0.,'def_basis':0.,'stamp':0.,
            'contributions':c['initial_eur'],'month':None,'last_session':None,
            'last_nav':None,'twr':1.,'orders':[]}

def advance(state,c,row,*,transitions,core_in,sat_in,defensive):
    """State step exactly follows the frozen Simulator's financial sequence."""
    s=copy.deepcopy(state)
    day=row['date'];price=float(row['equity']);bond=float(row['bond']);rf=float(row['rf'])
    if not math.isfinite(price) or price<=0 or not math.isfinite(rf) or rf<=-1:
        raise ValueError('INVALID_ACCOUNTING_INPUT')
    if s['last_session'] and day<=s['last_session']:
        raise ValueError('NON_MONOTONIC_ACCOUNTING_SESSION')
    core=s['core'];sat=s['sat']
    fee=c['strategy_fixed_fee_eur'];sr=c['slippage_each_side']
    def defvalue():
        return s['def_cash']+(s['def_units']*bond if s['def_units']>0 and math.isfinite(bond) else 0.)
    def total():
        return core['cash']+sat['cash']+core['units']*price+sat['units']*price+defvalue()-s['stamp']
    def log(kind,side,asset,gross,f,slip,tax=0.,note=''):
        s['orders'].append({'date':day,'kind':kind,'side':side,'asset':asset,'gross_eur':gross,
                            'fixed_fee_eur':f,'slippage_eur':slip,'tax_eur':tax,'note':note})
    def buy_eq(sl,kind,note):
        f=c['pac_fixed_fee_eur'] if kind=='PAC_ORDER' else fee
        amount=sl['cash']
        if amount<=f:return
        gross=(amount-f)/(1+sr)
        if gross<=0:return
        slip=gross*sr;sl['units']+=gross/price;sl['basis']+=gross;sl['cash']-=gross+f+slip
        log(kind,'BUY','EQUITY_PROXY',gross,f,slip,note=note)
    def sell_eq(sl,note):
        if sl['units']<=0:return
        raw=sl['units']*price;slip=raw*sr;gross=raw-slip
        tax=max(gross-fee-sl['basis'],0)*c['tax_equity']
        sl['cash']+=gross-fee-tax;sl['units']=0.;sl['basis']=0.
        log('STRATEGY_EQ_SELL','SELL','EQUITY_PROXY',gross,fee,slip,tax,note)
    def buy_def(amount):
        if defensive=='CASH' or not math.isfinite(bond) or amount<=fee:
            s['def_cash']+=amount;return
        gross=(amount-fee)/(1+sr);slip=gross*sr
        s['def_units']=gross/bond;s['def_basis']=gross;s['def_cash']+=max(0,amount-gross-fee-slip)
        log('STRATEGY_BOND_BUY','BUY','SHILLER_TREASURY_PROXY',gross,fee,slip,note='core defensive entry')
    def sell_def():
        if s['def_units']<=0:return
        if not math.isfinite(bond) or bond<=0:raise ValueError('MISSING_HELD_BOND_CLOSE')
        raw=s['def_units']*bond;slip=raw*sr;gross=raw-slip
        tax=max(gross-fee-s['def_basis'],0)*c['tax_bond']
        s['def_cash']+=gross-fee-tax;s['def_units']=0.;s['def_basis']=0.
        log('STRATEGY_BOND_SELL','SELL','SHILLER_TREASURY_PROXY',gross,fee,slip,tax,'core defensive exit')
    external=0.
    if s['last_session'] is None:
        buy_eq(core,'INITIAL','initial core');buy_eq(sat,'INITIAL','initial satellite')
        s['month']=day[:7]
    else:
        for sl in (core,sat):
            if sl['cash']>0:
                g=sl['cash']*rf;sl['cash']+=g-max(g,0)*c['tax_equity']
        if s['def_cash']>0:
            g=s['def_cash']*rf;s['def_cash']+=g-max(g,0)*c['tax_equity']
        s['stamp']+=max(total(),0)*c['annual_stamp_proxy']/252.
        if 'SATELLITE_EXIT' in transitions:sell_eq(sat,'satellite exit')
        elif 'SATELLITE_ENTRY' in transitions:buy_eq(sat,'STRATEGY_EQ_BUY','satellite re-entry')
        if 'CORE_EXIT' in transitions:
            sell_eq(core,'core exit');amount=core['cash'];core['cash']=0.;buy_def(amount)
        if 'CORE_ENTRY' in transitions:
            sell_def();core['cash']+=s['def_cash'];s['def_cash']=0.;buy_eq(core,'STRATEGY_EQ_BUY','core re-entry')
        if day[:7]!=s['month']:
            external=c['monthly_pac_eur'];s['contributions']+=external
            tn=max(total(),1e-9);cv=core['cash']+core['units']*price+defvalue();sv=sat['cash']+sat['units']*price
            if .5*(tn+external)-cv>=.5*(tn+external)-sv:
                if core_in:
                    core['cash']+=external;buy_eq(core,'PAC_ORDER','monthly PAC -> core')
                else:s['def_cash']+=external
            else:
                sat['cash']+=external
                if sat_in:buy_eq(sat,'PAC_ORDER','monthly PAC -> satellite')
            s['month']=day[:7]
    nav=total();ret=0. if s['last_nav'] is None else (nav-external)/s['last_nav']-1.
    s['twr']*=1+ret;s['last_nav']=nav;s['last_session']=day
    return s,{'date':day,'nav_eur':nav,'twr_index':s['twr'],
              'core_value_eur':core['cash']+core['units']*price+defvalue(),
              'satellite_value_eur':sat['cash']+sat['units']*price}
