# Coupon API and MCP

This repository publishes daily USD offer terms on GitHub Pages and includes a Node 22.13+ service. No packages or credentials are needed for lookups. The listing is independent and checkout eligibility depends on AliExpress.

- [All offers](https://aliexpresscodes.github.io/aliexpress-promo-code/api/v1/coupons.json) and [MCP definitions](https://aliexpresscodes.github.io/aliexpress-promo-code/api/v1/mcp.json)
- Per-code data at `api/v1/codes/{CODE}.json` for currently listed codes. A code can carry more than one customer rule.
- Static JSON is a dated snapshot. The runtime checks both endpoints in the campaign time zone. Use GLOBAL for worldwide campaigns and US for US-exclusive codes. No local currency conversions.
- Run `node service/server.mjs --http` and try `http://127.0.0.1:8787/api/best?country=US&amount=150&customer=returning`. The list route is `/api/coupons`, with optional country, amount, code, customer (new or returning) and site (guide or tables). For /api/best, supply country, amount and customer.
- A zero count means no eligible listing for that search. It does not prove expiration. Totals exclude taxes and shipping. Comparisons use USD cents.
- The local HTTP server also accepts JSON-RPC POST at /mcp. For standard input/output, use the config below with your absolute path. Add --local to use a fresh local site build instead of reading GitHub Pages.

```json
{"mcpServers":{"guide-coupons":{"command":"node","args":["/absolute/path/to/aliexpress-promo-code/service/server.mjs"]}}}
```

Tools: get_country_coupons, get_best_coupon, calculate_savings, get_new_customer_codes and check_coupon_expiration. They read listings only. No payment or coupon redemption occurs.

## Checkout reports

No reports are seeded. Published offers are supplied by the publisher. Blank checkout dates mean no documented test. Follow the report link and submit the prefilled issue without private or order information. Public GitHub reports expose the account on GitHub. The summary publishes only counts, a percentage of positive reports and the last reported success. Only reviewed submissions count. Add the issue number as a string key in approved-reports.json and its entire original title as the value. Commit this file through the repository. An edited title stops matching. The next Pages build counts only the latest matching report per account per offer. Remove the entry to revoke approval. Lock spam reports or close them as not planned to exclude them. A null percentage means no reports, not 0%. The Actions token only reads issues.

For a real editor test, use the offer's report_id in checkout-checks.json. Map that ID to an object with checked_at (ISO timestamp), result (accepted or rejected) and evidence_url (public HTTPS evidence without private details). Dates outside the window fail the build. Do not claim a purchase from a visitor report. Check customer rules, destination, time zone and terms after changing campaigns. Disable rejected or withdrawn offers promptly.

After building the site run `node service/publish.mjs` and `node --test service/*.test.mjs`. The worker source and database migrations are included for compatible hosting. The read-only local server never accepts visitor reports.


## Public read access

The shared host is https://aliexpresscodes-api.dressycob256.chatgpt.site. Use GET /api/best or /api/coupons with the site parameter. POST /api/mcp accepts read-only JSON-RPC tools. The managed /mcp connection can require authentication. Neither route accepts votes or coupon edits. The public host does not have a GitHub write token.

The service limits API and MCP calls to 60 per minute per network address (a shared counter when unavailable), with a combined limit of 600. Wait for Retry-After on HTTP 429. Minute-specific hashes and counters are cleared on the next active minute. Static Pages files have separate platform limits. For the local loopback server these counters live in memory.

Example review file format, using a fictitious issue number and offer ID:

```json
{"42":"[coupon] worked 000000000000000000000000"}
```

Review positive and negative reports by the same criteria. Never copy personal details or issue bodies. A visitor report does not constitute checkout evidence.
