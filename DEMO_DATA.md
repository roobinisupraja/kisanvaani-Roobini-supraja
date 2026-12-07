# Demo data

All subjects below are synthetic. Generate short-lived credentials locally using the server environment and `python -m scripts.issue_demo_token SUBJECT`. Open Support or Profile in each browser profile and paste the token into the sign-in form. Keep tokens off the shared screen and out of source control. The public dashboard opens as a guest without a token.

| Subject | Role | Demo use |
| --- | --- | --- |
| `F0001` | Farmer | Indore market, weather, photo upload and ticket ownership |
| `F0002` | Farmer | Second-account isolation |
| `S101` | Crop health and inputs expert | English or Hindi ticket review and resolution |
| `S001` | Indore field officer | Optional district-scoped comparison |
| `S900` | Admin | Optional assignment view |

The supplied JPEG fixtures are under `data/kisanvaani-data-pack/images/quality_tests/`. Use `leaf_too_dark.jpg` and `leaf_blurry.jpg` to demonstrate retake guidance and `leaf_clear_synthetic.jpg` for analysis. Choose English or Hindi for the handoff. The staff seed has no Marathi-speaking expert, so a Marathi ticket can stay pending.

The synthetic leaf exercises the upload and analysis flow. The required rust photo for Q036 is absent from the pack.
