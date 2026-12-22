# Cost

## AWS Free Tier (new plan)

- New accounts receive free credits on a free plan that lasts 6 months or until the credits run out, whichever comes first.
- Only free-tier-eligible instance types can be launched on the free plan: `t3.micro`, `t3.small`, `t4g.micro`, `t4g.small`, `c7i-flex.large` and `m7i-flex.large`.
- This project uses `c7i-flex.large` (2 vCPU, 4 GiB). Hermes runs comfortably with headroom for future skills.

## Cost controls

| Control | Setting |
|---|---|
| Zero-spend budget | Alerts as soon as any real charge appears |
| Monthly credit-usage budget | Excludes credits and refunds, so it tracks the real usage that credits are covering; email alert at 80% of the amount |
| Stop when idle | Instance stopped outside demos and testing; storage is the only charge while stopped |
| Auto-recovery after start | Gateway runs as a systemd service, so starting the instance brings the bot back with no manual steps |

## What costs money

| Item | Notes |
|---|---|
| EC2 compute | Charged per second while running; the largest cost if left on 24/7 |
| EBS gp3 20 GiB | Charged while the volume exists, even when the instance is stopped |
| Public IPv4 address | Charged while the instance is running |
| SSM Parameter Store (standard) | Free |
| SSM Session Manager | Free |
| Gemini API | Free tier in Google AI Studio, no billing enabled |
| Telegram Bot API | Free |

Check current prices for your region in the [AWS Pricing Calculator](https://calculator.aws/).

## Running 24/7 for longer

- Move to `t3.small` or `t4g.small` (ARM, cheaper) to stretch credits.
- After the free plan ends, consider a Savings Plan or a smaller instance, and keep the budgets in place.