# Atlas PAPER data freshness

The recovery workflow reads published reports and compares their sessions with
the expected NYSE and Xetra sessions. A successful scheduled job can still
leave the data pending. The health check stays pending after it requests a
retry and only reports current data after the published session advances.

On weekdays the check runs hourly at minute 43 UTC. Three Saturday checks
cover Friday closes. Completion of the independent ETF PAC workflow also
checks Confidence70. This event checks Confidence70 only so a PAC recovery
cannot repeatedly trigger itself. A manual run on main defaults to audit mode.

Confidence70 keeps its 17:30 New York cutoff. The ETF PAC check uses Xetra close
plus 90 minutes and reports the original macro gap separately. Monitor checks
allow a 45-minute gap or 150 minutes on Saturdays and keep observations
separate from decision data.

When a report is behind, the job may request a new run of the existing
workflow on main. It waits 25 minutes after the close cutoff, skips workflows
that are still queued or running, waits 45 minutes after the most recent run
and allows at most two dispatches per expected session for Confidence70 and
the ETF PAC. Existing scheduled runs keep their normal behavior. Scheduled
GitHub events are best effort. A recovery can only succeed once the original
provider publishes the required close.

The recovery job has read access to repository contents and Actions write
permission for dispatches. It uses the existing production workflows and
their existing execution guards. Pull requests run only the fixture tests.
The recovery job never writes file contents, prices, signals or ledgers.
