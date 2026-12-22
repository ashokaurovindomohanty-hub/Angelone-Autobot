# Dark Pool Sniper

The dashboard API and scheduler run as Vercel Python Functions. Cron calls are
configured in `vercel.json` using UTC and only schedule weekdays from 09:15
through 09:35 IST. State, settings, sampled futures order flow, shot counts,
and positions are stored in Vercel KV using its REST API.

## Vercel setup

1. Import the repository into Vercel and connect a Vercel KV database. Configure
   the KV integration's `KV_REST_API_URL` and `KV_REST_API_TOKEN` environment
   variables for Production.
2. Set `API_KEY`, `CLIENT_ID`, `PIN`, and `TOTP_SECRET` in Vercel's environment
   settings. Set `CRON_SECRET` to a random secret and
   `DARK_POOL_ALLOWED_ORIGINS` to the exact dashboard origin. Dashboard
   settings use same-origin API routes and do not need a service URL or token.
3. Keep `DARK_POOL_LIVE_TRADING=false` for paper trades. Live trading requires
   setting it to `true` and arming live orders in the widget.
4. Deploy on a Vercel plan that supports per-minute Cron Jobs (Pro or higher).
   Vercel sends `Authorization: Bearer $CRON_SECRET` to the cron endpoint.

The widget uses the deployed Vercel origin automatically. Its status,
configuration, and manual-fire routes are `/api/dark-pool/status`,
`/api/dark-pool/config`, and `/api/dark-pool/fire`. Scheduled routes are
`/api/dark-pool/cron-scan` and `/api/dark-pool/cron-manage`.

## Schedule and strategy

Vercel Cron uses UTC and minute-level schedules: `45-59 3 * * 1-5` samples
weekdays 09:15–09:29 IST, and `0-5 4 * * 1-5` manages entries/exits from
09:30–09:35 IST. The scheduled scan functions collect index-futures order-flow
snapshots during the first 15 minutes. The 09:30 cron invocation waits until
09:30:02 if it starts earlier, then evaluates the signal and attempts the
automatic entry. The 09:35 invocation submits exits for open positions. Vercel
Cron is not a seconds-precision scheduler and may delay delivery; 09:30:02 and
09:35 are therefore best-effort execution times, not guaranteed broker
timestamps.

The score is
`abs(gap_percent) * min(relative_volume, 3) * abs(order_flow_imbalance)`.
Gap direction and order-flow direction must agree, and relative volume must be
at least 1.0x its recent first-15-minute average. AUTO selects the highest
scoring index among Nifty, BankNifty, and Sensex. Positive alignment buys the
ATM call; negative alignment buys the ATM put at the nearest unexpired expiry.
Quantity is configured in lots, the contract lot size comes from AngelOne's
instrument master, and the configured limit price is used for entry.

Vercel KV's atomic Lua reservation enforces a maximum of two shot attempts per
IST calendar day and one automatic attempt, even under concurrent cron calls.
One additional attempt can be manually requested between 09:30:02 and 09:35.
Live entry orders are checked at exit time; unfilled entry orders are cancelled
before an exit is submitted. Exit orders remain tracked in KV until AngelOne
confirms completion. Paper mode is the default and does not place broker orders.

This scoring rule is a transparent baseline, not a validated trading strategy.
Vercel Cron delivery, market holidays, AngelOne API availability, and broker
order acceptance must be monitored. Cron schedules do not account for exchange
holidays.
