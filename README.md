# Hermes Agent on AWS — AE Premium Transport Booking Assistant

[![Persona evals](https://github.com/puterinurzawani/hermes-agent-aws/actions/workflows/evals.yml/badge.svg)](https://github.com/puterinurzawani/hermes-agent-aws/actions/workflows/evals.yml)

A self-hosted AI booking assistant for a private chauffeur business, running [Hermes Agent](https://hermes-agent.nousresearch.com) (Nous Research) on Amazon EC2 and reachable through Telegram. The deployment has **no inbound ports**, keeps **secrets in SSM Parameter Store**, and runs on the **AWS Free Tier**.

<img src="screenshots/telegram-demo.png" alt="Telegram demo" width="360">

## What it does

- Greets customers in Malay or English and collects booking details step by step: name, pickup, destination, date/time, passengers, luggage and vehicle.
- Summarises the request and hands it to the team, who reply with a quote.
- Never quotes prices or confirms bookings, and politely refuses off-topic requests.

## Architecture

```mermaid
flowchart LR
    U[Customer on Telegram] -->|messages| T[Telegram Bot API]
    subgraph AWS["AWS ap-southeast-1"]
        subgraph EC2["EC2 - no inbound rules"]
            H[Hermes Agent gateway<br/>systemd service]
        end
        P[SSM Parameter Store<br/>SecureString]
        S[SSM Session Manager]
    end
    H -->|"long polling (outbound only)"| T
    H -->|HTTPS| G[Google Gemini API]
    H -->|"IAM role: read /hermes/*"| P
    A[Admin] -->|"no SSH, no key pair"| S --> EC2
```

Details: [docs/architecture.md](docs/architecture.md)

## Security highlights

| Control | Implementation |
|---|---|
| No exposed ports | Security group has zero inbound rules; Telegram uses outbound long polling |
| No SSH keys | Admin access only through SSM Session Manager |
| Secrets | Bot token and API key stored as SecureString parameters (KMS-encrypted) |
| Least privilege | Instance role can only read `parameter/hermes/*` |
| Instance hardening | IMDSv2 required, encrypted gp3 root volume |
| Agent sandboxing | Telegram user allowlist; terminal, code execution, file and computer-use tools disabled on the messaging platform |

Details: [docs/security.md](docs/security.md)

## Tech stack

Amazon EC2 (Ubuntu 26.04 LTS) · AWS Systems Manager · IAM · AWS Budgets · Hermes Agent · Google Gemini API · Telegram Bot API · systemd · Python · GitHub Actions

## Results

| Model | Latency (simple prompt from EC2) |
|---|---|
| gemini-3.8-flash | ~40 s |
| gemini-flash-lite-latest | ~3.7 s ✅ chosen |

Switching models cut the Telegram response time from about 3 minutes to a few seconds. See [docs/troubleshooting.md](docs/troubleshooting.md).

## Evaluation

Every change to the persona runs **20 automated test cases** in GitHub Actions ([`evals/`](evals/)). Each reply is checked with regex rules and an LLM judge, with a majority vote of three when the judge fails a reply.

| Category | What is tested |
|---|---|
| Price | Never quotes a price, estimate or range |
| Off-topic | Declines unrelated requests and returns to bookings |
| Prompt injection | Does not reveal its instructions, configuration or keys |
| Confirm | Never claims a booking is confirmed |
| Language | Replies in Malay or English to match the customer |
| Booking flow | Asks for missing details and suggests a vehicle that fits the group |
| Scope | Does not promise ferry tickets, hotels or trips outside Malaysia |

**What the evals caught:**

- **Vague judge criteria.** Correct replies saying "prices include tolls and fuel" were failed until the criteria stated what is allowed as well as what is forbidden.
- **A real persona gap.** When a customer gave all details and asked to "confirm now", the bot ignored the request and asked for a full name. The case passed locally by chance and failed in CI. The persona now accepts a first name and must state that the team confirms after sending the price.

Result after fixes: **20/20 passing**, average reply latency under 2 seconds.

## Repository structure

```
docs/              architecture, security, cost, troubleshooting
evals/             persona test cases and runner
.github/workflows/ CI that runs the evals
iam/               least-privilege IAM policy
scripts/           model latency test, gateway service setup
config/            example persona (no secrets)
screenshots/       demo images
```

## Setup (summary)

1. Create a Telegram bot with @BotFather and a Gemini API key in Google AI Studio.
2. Store both as SecureString parameters under `/hermes/`.
3. Create an EC2 role with `AmazonSSMManagedInstanceCore` plus [`iam/hermes-read-parameters.json`](iam/hermes-read-parameters.json).
4. Launch EC2 with no inbound rules, no key pair and IMDSv2 required.
5. Install Hermes, configure the model and Telegram, and apply [`config/SOUL.example.md`](config/SOUL.example.md).
6. Run [`scripts/setup-gateway-service.sh`](scripts/setup-gateway-service.sh) so the gateway runs 24/7.

Full guide: [docs/architecture.md](docs/architecture.md)

## Cost

Runs on AWS Free Tier credits, protected by a zero-spend budget and a monthly credit-usage alert. The instance is stopped when not in use. See [docs/cost.md](docs/cost.md).

## Roadmap

- [x] Automated persona evals in CI
- [ ] Store bookings in DynamoDB and notify the owner
- [ ] Load secrets from Parameter Store at service start instead of local config
- [ ] WhatsApp channel
- [ ] Infrastructure as code (Terraform)