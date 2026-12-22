# Architecture

## Overview

| Component | Choice | Why |
|---|---|---|
| Compute | Amazon EC2, `c7i-flex.large`, Ubuntu Server 26.04 LTS, `ap-southeast-1a` | Free-tier-eligible, close to users in Malaysia |
| Storage | 20 GiB gp3, encrypted with `aws/ebs` | Enough for Hermes, Python and logs |
| Admin access | SSM Session Manager | No SSH port, no key pair to leak |
| Secrets | SSM Parameter Store (SecureString, `alias/aws/ssm`) | Encrypted, IAM-controlled, free |
| Agent | Hermes Agent v1.0.8 (Nous Research) | Open-source agent with a built-in Telegram gateway |
| Model | Google Gemini API, `gemini-flash-lite-latest` | Free tier, ~4 s responses |
| Channel | Telegram Bot API, long polling | Works without any inbound port |
| Process manager | systemd user service with linger | Survives logout and reboot |

## Request flow

1. A customer sends a message to the bot on Telegram.
2. The Hermes gateway on EC2 receives it by long polling the Telegram Bot API (an outbound HTTPS connection).
3. Hermes checks the sender against its allowlist, adds the persona from `SOUL.md` and calls the Gemini API.
4. The reply goes back to Telegram over the same outbound connection.

The instance never accepts inbound connections.

## Setup guide

### 1. Telegram bot and Gemini key

- Create a bot with @BotFather and copy its token.
- Find your Telegram user ID (for example with @RawDataBot) for the allowlist.
- Create an API key in Google AI Studio. Stay on the free tier and do not enable billing.

### 2. Store secrets in Parameter Store

Read each secret without echoing it or saving it to shell history:

```bash
read -rs TOKEN && aws ssm put-parameter --name /hermes/telegram-bot-token \
  --type SecureString --value "$TOKEN" --region ap-southeast-1 && unset TOKEN

read -rs KEY && aws ssm put-parameter --name /hermes/gemini-api-key \
  --type SecureString --value "$KEY" --region ap-southeast-1 && unset KEY
```

### 3. IAM role for the instance

Create the role `hermes-ec2-role` (trusted entity: EC2) with:

- AWS managed policy `AmazonSSMManagedInstanceCore`
- Inline policy [`iam/hermes-read-parameters.json`](../iam/hermes-read-parameters.json), with `ACCOUNT_ID` replaced by your account ID

### 4. Launch the instance

| Setting | Value |
|---|---|
| AMI | Ubuntu Server 26.04 LTS |
| Instance type | `c7i-flex.large` (or another free-tier-eligible type) |
| Key pair | Proceed without a key pair |
| Security group | New group `hermes-sg` with **no inbound rules** |
| Public IP | Enabled (needed for outbound internet without a NAT gateway) |
| Storage | 20 GiB gp3, encrypted |
| IAM instance profile | `hermes-ec2-role` |
| Metadata | IMDSv2 required |

Wait for the status checks to pass, then connect with **Connect → Session Manager**.

### 5. Verify secret access

```bash
sudo su - ubuntu
aws ssm get-parameter --name /hermes/gemini-api-key --with-decryption \
  --region ap-southeast-1 --query Parameter.Value --output text | wc -c
```

A non-zero length confirms that the role works, without printing the secret.

### 6. Install and configure Hermes

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
hermes model           # provider and model
hermes setup gateway   # Telegram token, allowlist, home channel
hermes tools           # tools per platform
```

| Setting | Value |
|---|---|
| Provider | Google Gemini (API key) |
| Model | `gemini-flash-lite-latest` |
| Reasoning effort | low |
| Telemetry | off |
| Telegram allowlist | your Telegram user ID |
| Telegram tools | Skills, Memory, Clarifying Questions only |

### 7. Persona

Back up the default persona and replace it with [`config/SOUL.example.md`](../config/SOUL.example.md):

```bash
cp ~/.hermes/SOUL.md ~/.hermes/SOUL.md.original
nano ~/.hermes/SOUL.md
```

### 8. Run 24/7

```bash
bash scripts/setup-gateway-service.sh
```

The gateway now runs as a systemd user service and starts again after a reboot or an instance stop/start.