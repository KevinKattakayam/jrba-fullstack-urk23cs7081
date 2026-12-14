# Bug Fix Summary

| # | Ticket | Side | Cause in the code | Fix | Test that proves it |
|---|---|---|---|---|---|
| 1 | T1 - Quote validation failure | Contract | The request used `start` instead of `start_hour`. | Changed the parameter to `start_hour`. | `buildQuoteUrl uses the quote API parameter names` |
| 2 | T2 - Quote displays NaN | Contract | The client read `quote.total_amount` instead of `quote.total`. | Used the correct API response field `quote.total`. | `quoteSummary uses the API total for a two-hour quote` |
| 3 | T3 - Incorrect peak-hour pricing | Server | The condition `hour > PEAK_FROM` excluded 18:00. | Changed the condition to `hour >= PEAK_FROM`. | `test_quote_peak_starts_at_18` |
| 4 | T4 - Closing-time booking rejected | Server | The `>=` comparison rejected bookings ending exactly at 22:00. | Changed the comparison to `>` to allow bookings ending at closing time. | `test_check_slot_accepts_booking_ending_at_close` |
| 5 | T5 - Incorrect GST rounding | Server | Using `int()` truncated fractional GST values. | Applied half-up rounding using integer arithmetic. | `test_quote_gst_rounds_half_rupee_up` |
| 6 | T6 - Incorrect Indian date | Client | The `toISOString()` method returned the UTC date. | Used `Intl.DateTimeFormat` with the `Asia/Kolkata` timezone. | `todayISO returns the Indian date after the UTC day boundary` |
