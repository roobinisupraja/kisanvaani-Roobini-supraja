# Demo data

All subjects below are synthetic. Generate short-lived credentials locally using the server environment and `python -m scripts.issue_demo_token SUBJECT`. Pass the resulting token directly to the local sign-in form in each browser profile. Keep it off the shared screen and out of source control.

| Subject | Role | Demo use |
| --- | --- | --- |
| `F0001` | Farmer | Indore market, weather, photo upload and ticket ownership |
| `F0002` | Farmer | Second-account isolation |
| `S101` | Crop health and inputs expert | English or Hindi ticket review and resolution |
| `S001` | Indore field officer | Optional district-scoped comparison |
| `S900` | Admin | Optional assignment view |

The supplied JPEG fixtures are under `data/kisanvaani-data-pack/images/quality_tests/`. Use `leaf_too_dark.jpg` and `leaf_blurry.jpg` to demonstrate retake guidance and `leaf_clear_synthetic.jpg` for analysis. Choose English or Hindi for the handoff. The staff seed has no Marathi-speaking expert, so a Marathi ticket can stay pending.
