# Demo data

`cd backend && uv run python -m ara.seed` loads a small Austin world. It is idempotent. Phone codes use the dev OTP (`424242` by default) if you would rather create the same people through the API.

| Person | Phone | Place in the world |
|---|---|---|
| Avery Cole | +15125550100 | Support admin |
| Jordan Hale | +15125550101 | Owner of 1842 Maple Street |
| Priya Shah | +15125550102 | Manager of Barton Flats unit 2, no owner |
| Sam Ortiz | +15125550103 | Dispatcher at Hill Country Home Service |
| Riley Nguyen | +15125550104 | Technician at Hill Country Home Service |
| Morgan Ellis | +15125550105 | Onboarding specialist at Hill Country Home Service |
| Casey Brooks | +15125550106 | Manager at Lone Star HVAC, not hired on Maple |
| Elena Voss | +15125550107 | No memberships until she claims a house |

Maple has a Whirlpool WED7120HC dryer. Hill Country is hired there. One job is already completed (no heat, heating element, labor and part, tax, paid). Another job is open and assigned to Riley (rumbling from the drum). Lone Star has no link to Maple and cannot read either job.

Barton Flats is a building with unit 2. Priya is the only member. Elena can file an ownership claim; only Avery can confirm it.

Morgan has a draft at 15 Rainey Street with a refrigerator entered and a claim invite ready for Jordan. Morgan can edit that draft and cannot edit Maple.
