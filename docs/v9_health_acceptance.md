# V9 expanded health and backup checks

- Seven recognized local store schemas checked independently. Invalid, uninitialized and healthy records are distinguished; no personal record contents returned. Existing dependency and core diagnostics retained.
- One measured CPU sample with psutil or Windows native fallback, process CPU counter, existing RAM pressure and recent recorded outcome counts. Missing GPU, token and spending telemetry explicitly unavailable. No provider connection or model load claims.
- Backup rehearsal checks recognized top-level application schemas after temporary restore, in addition to manifest and JSON validation. Unknown schemas are reported separately; live data remains unchanged.

Windows acceptance: 23 backend tests, including actual desktop HTTP proxy and original capability regression, and five desktop tests passed. Build and lint passed. Vite bundle-size advisory remains. All three audit families remain partial because live provider/model diagnostics, complete backup coverage and provider usage telemetry are still outstanding.
