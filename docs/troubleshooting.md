# Troubleshooting

Issues met while building this project, with the fix for each.

## Replies on Telegram take minutes

**Symptom:** The first Telegram reply took about 3 minutes. Gateway logs showed `Title generation failed: The read operation timed out`.

**Diagnosis:** Measured model latency directly from the instance with [`scripts/test-gemini-models.sh`](../scripts/test-gemini-models.sh):

```
gemini-3.8-flash          HTTP 200 in 40.41s
gemini-2.5-flash          HTTP 404 in 0.06s
gemini-flash-lite-latest  HTTP 200 in 3.75s
```

- `200`: the model works; the time shows how fast it is
- `404`: the model is not available for this key
- `429`: the free-tier quota is exhausted or rate limited

**Fix:** Switched to `gemini-flash-lite-latest` with `hermes model` and restarted the gateway. Replies now arrive in a few seconds.

## "Gateway already serves profile 'default'"

**Symptom:** `hermes gateway run` refused to start because an older gateway process was still running with the old config.

**Fix:**

```bash
hermes -p default gateway restart
```

## Bot stops when the Session Manager tab closes

**Symptom:** The gateway was running in the foreground, so it depended on the open session.

**Fix:** Install it as a systemd user service and enable linger so it survives logout and reboot:

```bash
bash scripts/setup-gateway-service.sh
```

The output should end with:

```
✓ User gateway service is running
✓ Systemd linger is enabled (service survives logout)
```

## `OpenAI client aborted (stream_interrupt_abort ...)` warning

**Cause:** A new message arrived while the previous reply was still being generated. Hermes cancels the old run and answers the new message, and Telegram shows "Redirected current run".

**Action:** None needed.

## @userinfobot does not reply

**Fix:** Use @RawDataBot instead and read `message.from.id` to get your Telegram user ID for the allowlist.

## Old conversation context after changing the persona

**Fix:** Send `/new` in Telegram and choose **Approve Once** to start a fresh session.