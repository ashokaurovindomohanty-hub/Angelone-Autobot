# Dark Pool Sniper

The dashboard widget connects to a separate always-on service. The service uses a
persistent SQLite volume for daily shot limits, sampled market depth, and open
positions. Run one service replica against the volume; multiple replicas are not
supported.

## Configure and run

1. Copy `.env.example` to `.env`, set the AngelOne credentials, a unique
   `SNIPER_TOKEN`, and the exact dashboard origin in
   `DARK_POOL_ALLOWED_ORIGINS`.
2. Leave `DARK_POOL_LIVE_TRADING=false` until paper trades and order handling
   have been validated. Set it to `true` only when live execution is intended.
3. Run `docker compose up -d --build` on an always-on Docker host with persistent
   storage. Put the service behind HTTPS; do not expose port 8080 directly to
   the public internet.
4. In the dashboard widget, enter the HTTPS service URL and API token, choose
   AUTO or an index, quantity in lots, and the option limit price. Save with
   "Enable scheduled shot" checked. Live execution additionally requires both
   the server setting above and the widget's live-arm confirmation.

The token remains only in the current page's password field and is not stored
in browser storage. The service requires it for every endpoint and only permits
browser origins listed in `DARK_POOL_ALLOWED_ORIGINS`.

## Render deployment

Create a Render Blueprint from this repository and apply `render.yaml`. Set
`API_KEY`, `CLIENT_ID`, `PIN`, `TOTP_SECRET`, and `DARK_POOL_ALLOWED_ORIGINS`
in the Render service environment. Render generates `SNIPER_TOKEN`; copy its
value into the dashboard widget. The blueprint provisions an always-on Starter
web service in Singapore, a persistent disk at `/data`, and `/healthz` health
checks. Keep one service instance because the SQLite store is single-writer.

## Signal and schedule

On weekdays, the scheduler sleeps outside 09:15–09:35 IST. During its active
window it samples Nifty, BankNifty, and Sensex index-futures market depth
during 09:15–09:29 IST. At 09:30:02 IST it compares the futures'
opening gap to the previous daily close, their first-15-minute volume to the
mean first-15-minute volume available in the prior 30 calendar days, and the
sampled bid/ask quantity imbalance:

`score = abs(gap_percent) * min(relative_volume, 3) * abs(order_flow_imbalance)`

A candidate is eligible only when gap and order-flow direction agree and
relative volume is at least 1.0x its recent average. AUTO selects the eligible
index with the highest score; positive alignment buys the ATM call and negative
alignment buys the ATM put at the nearest unexpired option expiry. Quantity is
entered in lots; the service gets the lot size from AngelOne's instrument master.
The entered limit price is sent with the entry order.

The scheduler makes one automatic attempt per day. The dashboard can request
one additional shot between 09:30:02 and 09:35 IST. SQLite atomically enforces
the two-shot daily maximum, including across service restarts. Open positions
are sent an exit order at 09:35 IST; live entries are checked for fills and
unfilled entry orders are cancelled before the exit is submitted. Exit orders
remain tracked until AngelOne reports completion. Paper mode records simulated
entries and exits without placing broker orders.

This signal is a transparent baseline, not a validated trading strategy.
AngelOne API availability, instrument metadata, order acceptance, and market
holidays must be monitored. The process must remain running for timed exits;
the persistent volume must remain attached. Live order execution is disabled
unless both the environment gate and dashboard arm are enabled.
