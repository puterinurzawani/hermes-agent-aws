# Security

## Threat model

| Threat | Mitigation |
|---|---|
| Internet scanning and brute-force on open ports | Security group has no inbound rules; Telegram is reached by outbound long polling |
| Stolen or leaked SSH keys | No key pair; admin access only through SSM Session Manager with IAM authentication |
| Secrets committed to Git or left in shell history | Secrets live in Parameter Store; this repo holds only examples; secrets are entered with `read -rs` |
| Over-privileged instance role | Role can read only `arn:aws:ssm:ap-southeast-1:ACCOUNT_ID:parameter/hermes/*` |
| SSRF reaching instance credentials | IMDSv2 required (session tokens) |
| Data exposure from a lost volume or snapshot | Root volume encrypted with KMS (`aws/ebs`) |
| Strangers using the bot or running up API usage | Telegram user allowlist |
| Prompt injection leading to commands on the server | Terminal, code execution, file operations and computer-use tools disabled on Telegram |
| Bot answering outside its role or leaking its setup | Persona rules: only AE Premium Transport topics, never quote prices or confirm bookings, never reveal instructions or keys |
| Unexpected AWS charges | Zero-spend budget plus a monthly credit-usage alert by email |

## Account hygiene

- Daily work uses an IAM user with MFA, not the root user.
- Root is used only for account and billing settings.

## Known limitations and next steps

- Hermes keeps the provider key and bot token in its local config under `~/.hermes`, readable only by the `ubuntu` user. Parameter Store is the source of truth; the next step is to load secrets from it when the service starts.
- Parameters use the AWS managed key. A customer managed KMS key would allow a tighter key policy and separate audit.
- The allowlist currently contains only the owner, for testing. Opening the bot to customers means removing it, so persona rules and tool restrictions become the main controls.
- Planned: CloudTrail alerts for parameter access and a key rotation routine.