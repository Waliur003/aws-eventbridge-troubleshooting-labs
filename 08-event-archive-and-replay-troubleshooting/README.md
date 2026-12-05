# Lab 08 — Amazon EventBridge Archive and Replay Troubleshooting

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to troubleshoot Amazon EventBridge Archive and Replay failures in a production-style event-driven application.

Amazon EventBridge Archive allows organizations to retain events from an event bus and replay those events later for recovery, testing, or investigation.

Archives can help companies recover from:

- Disabled EventBridge rules.
- Application deployment failures.
- Temporary downstream outages.
- Incorrect event-processing configurations.
- Missed application events.
- Disaster recovery scenarios.
- Failed application migrations.

However, archive and replay systems can fail because of incorrect event patterns, replay time windows, unavailable archives, incorrect destinations, and disabled processing rules.

In this lab, we create a payment-processing architecture using a custom EventBridge bus, an EventBridge rule, an SQS queue, and an EventBridge archive.

First, we deliberately configure the archive with an incorrect event pattern.

We demonstrate that a payment event reaches the live SQS queue but does not match the archive filter.

Next, we correct the archive configuration.

We disable the processing rule to simulate a production outage and publish another payment event.

The event is eligible for archival but is not delivered to the disabled rule's target.

We restore the processing rule, verify live delivery, and replay the archived event to recover the missed payment notification.

Finally, we investigate the replay result, review security and reliability considerations, and clean up temporary AWS resources.

**Primary Learning Outcome:** Learn to distinguish successful live event delivery from archival retention, recover missed events through EventBridge Replay, and verify downstream processing safely.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-EB-008 |
| Incident Name | Archive and Replay Troubleshooting |
| Difficulty | Intermediate–Advanced |
| Primary Service | Amazon EventBridge |
| Target Service | Amazon SQS |
| Recovery Mechanism | EventBridge Archive and Replay |
| Monitoring | Amazon CloudWatch |
| Security | AWS IAM and resource-based policies |
| Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| Event Bus | `eb-lab08-payment-bus` |
| Processing Rule | `eb-lab08-payment-rule` |
| Target Queue | `eb-lab08-payment-queue` |
| Archive | `eb-lab08-payment-archive` |
| Replay | `eb-lab08-payment-replay` |
| Target ID | `PaymentQueueTarget` |
| Event Source | `com.lab08.payments` |
| Detail Type | `PaymentCompleted` |
| Archive Retention | 7 days |
| Fault 1 | Incorrect archive event pattern |
| Fault 2 | Disabled EventBridge processing rule |
| Remediation | Correct archive pattern and enable rule |
| Recovery | Replay archived event |
| Project Tag | `EventBridge-Troubleshooting-Lab08` |

### Incident Classification

**Category:** Event-Driven Disaster Recovery Failure

**Failure Type:** Archive Filtering and Processing Rule Configuration

**Business Impact:** Payment notifications may not be retained or delivered during an outage.

### Test Events

| Event | Description |
|---|---|
| PAY-8001 | Archive-pattern failure |
| PAY-8002 | Event published during processing outage |
| PAY-8003 | Live delivery after rule recovery |
| PAY-8002 Replay | Historical event recovery |

---

## 02. Learning Objectives

This lab covers:

1. Amazon EventBridge architecture.
2. Custom event buses.
3. EventBridge rules.
4. Event patterns.
5. SQS targets.
6. Resource-based SQS permissions.
7. EventBridge archives.
8. Archive event patterns.
9. Archive creation.
10. Archive updates.
11. Archive retention.
12. Archive state.
13. Archive event counts.
14. EventBridge replay.
15. Replay time windows.
16. Replay destinations.
17. Replay rule filtering.
18. Replay metadata.
19. Replay execution states.
20. EventId correlation.
21. Rule enable and disable operations.
22. Controlled fault injection.
23. AWS CLI troubleshooting.
24. Linux Bash scripting.
25. jq JSON processing.
26. Root cause analysis.
27. Disaster recovery procedures.
28. Replay idempotency.
29. Cloud Security Engineering.
30. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

A payment-processing application publishes payment completion events to an Amazon EventBridge event bus.

An EventBridge rule forwards the events to an SQS queue.

A downstream worker consumes these messages and updates application records.

The company also maintains an EventBridge archive to support event recovery.

### Normal Operation

```text
Payment Application
        |
        v
Custom EventBridge Bus
        |
        +--------------------+
        |                    |
        v                    v
Processing Rule        Event Archive
        |                    |
        v                    v
Primary SQS Queue      Retained Events
        |
        v
Payment Processing
```

### Incident A — Archive Pattern Failure

An engineer configures the archive to retain `PaymentFailed` events instead of `PaymentCompleted` events.

The live processing rule remains correct.

Payment notifications reach SQS but are excluded from the archive.

### Incident B — Processing Outage

After the archive configuration is repaired, the processing rule is disabled during a deployment.

A payment event enters EventBridge.

The archive remains enabled, but the processing rule does not deliver the event to SQS.

### Recovery Requirement

Engineers must:

1. Identify the archive filter mismatch.
2. Correct the archive configuration.
3. Confirm the processing rule is disabled.
4. Restore live processing.
5. Replay the missed archived event.
6. Verify successful SQS delivery.

### Potential Business Impact

- Missing payment notifications.
- Delayed financial reporting.
- Incomplete event-driven workflows.
- Lost recovery opportunities.
- Repeated processing if replay is not idempotent.
- Reduced application reliability.

---

## 04. AWS Architecture — Healthy Operation

```text
                  Payment Application
                          |
                          v
                     PutEvents
                          |
                          v
                 Custom EventBridge Bus
                          |
             +------------+------------+
             |                         |
             v                         v
       EventBridge Rule          EventBridge Archive
          ENABLED                    ENABLED
             |                         |
             v                         v
        Pattern Match             Pattern Match
             |                         |
             v                         v
         SQS Target              Archived Events
             |
             v
        Payment Queue
             |
             v
      Downstream Processing
```

### Component Responsibilities

| Component | Purpose |
|---|---|
| Payment Application | Publishes payment events |
| EventBridge Bus | Accepts payment events |
| Processing Rule | Matches PaymentCompleted events |
| SQS Queue | Receives live and replayed messages |
| Archive | Retains matching historical events |
| Replay | Resends archived events to the source bus |
| SQS Policy | Authorizes rule-to-queue delivery |
| AWS CLI | Creates and investigates resources |

---

## 05. AWS Architecture — Archive Failure

```text
                 Payment Application
                         |
                         v
                   EventBridge Bus
                         |
             +-----------+-----------+
             |                       |
             v                       v
        Processing Rule          Event Archive
        PaymentCompleted         PaymentFailed
             |                       |
             v                       X
         SQS Target             Pattern Mismatch
             |                       |
             v                       v
       Event Delivered          Event Not Archived
```

### Failure Explanation

The processing rule and archive use independent event patterns.

The processing rule matches:

```text
PaymentCompleted
```

The faulty archive matches:

```text
PaymentFailed
```

Therefore, PAY-8001 is delivered to SQS but not retained by the archive.

### Important Lesson

Successful event delivery to an SQS target does not prove that an archive retained the event.

---

## 06. AWS Architecture — Outage and Replay

### During Outage

```text
Payment Application
        |
        v
EventBridge Bus
        |
        +------------------------+
        |                        |
        v                        v
Processing Rule             Event Archive
   DISABLED                    ENABLED
        |                        |
        X                        v
No Live Delivery           PAY-8002 Retained
```

### During Recovery

```text
EventBridge Archive
        |
        v
StartReplay
        |
        v
Original Event Bus
        |
        v
Restored Processing Rule
        |
        v
SQS Target
        |
        v
PAY-8002 Recovered
```

### Key Principle

EventBridge Replay sends archived events back to their original event bus.

Rules on that bus process the replayed events according to the replay destination configuration.

---

## 07. Understanding EventBridge Archives

An EventBridge archive retains events from a specified event bus.

Archives support:

- Event pattern filters.
- Retention periods.
- Event replay.
- Disaster recovery.
- Historical event investigation.

### Archive Configuration

| Property | Purpose |
|---|---|
| ArchiveName | Unique archive identifier |
| EventSourceArn | Source event bus |
| EventPattern | Filter for archived events |
| RetentionDays | Event retention period |
| State | Current archive state |
| EventCount | Approximate stored event count |
| SizeBytes | Approximate archive storage size |

### Archive States

Common archive states include:

```text
CREATING
ENABLED
UPDATING
DISABLED
CREATE_FAILED
UPDATE_FAILED
```

### Important Limitation

An archive cannot recover events that were never retained.

Changing the archive pattern does not retroactively store historical events that were excluded by the old pattern.

---

## 08. Understanding EventBridge Replay

EventBridge Replay sends archived events back to the event bus that originally received them.

### Required Replay Parameters

| Parameter | Purpose |
|---|---|
| ReplayName | Unique replay name |
| EventSourceArn | Archive ARN |
| EventStartTime | Earliest selected event time |
| EventEndTime | Latest selected event time |
| Destination | Source event bus and optional rule filters |

### Replay States

```text
STARTING
RUNNING
COMPLETED
FAILED
CANCELLING
CANCELLED
```

### Replay Metadata

Replayed EventBridge events include:

```text
replay-name
```

This field helps distinguish historical replay traffic from ordinary live events.

### Important Replay Behaviors

- Events are replayed back to their source event bus.
- Selected EventBridge rules can receive replayed events.
- Replay occurs in approximately one-minute event-time groups.
- Exact original event ordering is not guaranteed.
- Previously replayed events are not automatically archived again.
- Completed replay operations still require downstream verification.

---

## 09. Archive vs. Replay vs. DLQ

| Feature | Archive | Replay | DLQ |
|---|---|---|---|
| Purpose | Store historical events | Recover archived events | Preserve failed deliveries |
| Source | Event bus | EventBridge archive | Failed target invocation |
| Retention | Configurable | Uses existing archive | SQS retention |
| Trigger | Matching bus events | Explicit replay operation | Delivery failure |
| Recovery | Requires replay | Sends events to original bus | Requires separate recovery process |
| Main Risk | Incorrect filter | Duplicate processing | Incorrect DLQ permissions |

### Production Recommendation

For important event-driven applications, archives and DLQs solve different reliability problems.

Using both can improve recovery options when configured correctly.

---

## 10. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Bash.
- jq.
- AWS credentials.

### Relevant IAM Permissions

```text
sts:GetCallerIdentity

events:CreateEventBus
events:DescribeEventBus
events:DeleteEventBus
events:PutRule
events:DescribeRule
events:DisableRule
events:EnableRule
events:PutTargets
events:ListTargetsByRule
events:RemoveTargets
events:DeleteRule
events:PutEvents
events:TestEventPattern

events:CreateArchive
events:DescribeArchive
events:UpdateArchive
events:DeleteArchive

events:StartReplay
events:DescribeReplay
events:ListReplays
events:CancelReplay

sqs:CreateQueue
sqs:GetQueueUrl
sqs:GetQueueAttributes
sqs:SetQueueAttributes
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:DeleteQueue
```

These are relevant API actions, not a complete IAM permissions policy.

### Safety Rules

- Use dedicated Lab 08 resources.
- Do not replay real payment events.
- Use fabricated payment identifiers.
- Verify the AWS account and Region.
- Keep account-specific configurations private.
- Record replay time boundaries.
- Verify downstream consumer idempotency before any real replay.
- Confirm historical event recovery before deleting the archive.
- Clean up temporary resources.

---

## 11. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-eventbridge-troubleshooting-labs

mkdir -p 08-event-archive-and-replay-troubleshooting

cd 08-event-archive-and-replay-troubleshooting

mkdir -p evidence
```

### Step 2 — Verify Tools

```bash
aws --version

jq --version

aws sts get-caller-identity
```

### Step 3 — Install jq

```bash
sudo apt update

sudo apt install -y jq
```

### Step 4 — Configure Environment Variables

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

export ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

export BUS_NAME="eb-lab08-payment-bus"
export RULE_NAME="eb-lab08-payment-rule"

export QUEUE_NAME="eb-lab08-payment-queue"

export ARCHIVE_NAME="eb-lab08-payment-archive"
export REPLAY_NAME="eb-lab08-payment-replay"

export TARGET_ID="PaymentQueueTarget"

export PROJECT_TAG="EventBridge-Troubleshooting-Lab08"

export BUS_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:event-bus/${BUS_NAME}"

export RULE_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:rule/${BUS_NAME}/${RULE_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"

export ARCHIVE_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:archive/${ARCHIVE_NAME}"
```

### Step 5 — Verify Variables

```bash
echo "$ACCOUNT_ID"
echo "$BUS_ARN"
echo "$RULE_ARN"
echo "$QUEUE_ARN"
echo "$ARCHIVE_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Private AWS incident evidence
evidence/

# Generated account-specific configuration
queue-policy.json
queue-attributes.json
target.json
replay-destination.json
lab08-resources.env

# Environment
.env
.env.*

# Logs and credentials
*.log
*.pem
*.key
EOF
```

---

## 12. Verify Existing AWS Resources

### Check Event Bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Check Archive

```bash
aws events describe-archive \
  --archive-name "$ARCHIVE_NAME" \
  --region "$AWS_REGION"
```

### Check Replay

```bash
aws events describe-replay \
  --replay-name "$REPLAY_NAME" \
  --region "$AWS_REGION"
```

### Check SQS Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

### Expected Result

For a new lab, the resources should not exist.

If a named resource already exists, verify its ownership before proceeding.

---

## 13. Create the Custom EventBridge Bus

### Step 1 — Create Event Bus

```bash
aws events create-event-bus \
  --name "$BUS_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/bus-created.json
```

### Step 2 — Describe Event Bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/bus-baseline.json
```

### Step 3 — Verify ARN

```bash
jq -e \
  --arg arn "$BUS_ARN" \
  '.Arn == $arn' \
  evidence/bus-baseline.json
```

Expected:

```text
true
```

### Expected Outcome

The custom EventBridge bus is available for payment events.

---

## 14. Create the SQS Processing Queue

### Step 1 — Create Queue

```bash
aws sqs create-queue \
  --queue-name "$QUEUE_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/queue-created.json
```

### Step 2 — Retrieve Queue URL

```bash
export QUEUE_URL=$(aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 3 — Verify Queue

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names QueueArn \
  --region "$AWS_REGION" \
  > evidence/queue-baseline.json
```

### Step 4 — Validate ARN

```bash
jq -e \
  --arg arn "$QUEUE_ARN" \
  '.Attributes.QueueArn == $arn' \
  evidence/queue-baseline.json
```

Expected:

```text
true
```

---

## 15. Create SQS Resource Policy and Processing Rule

### Step 1 — Create SQS Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowEventBridgeLab08",
        Effect: "Allow",
        Principal: {
          Service: "events.amazonaws.com"
        },
        Action: "sqs:SendMessage",
        Resource: $queue,
        Condition: {
          ArnEquals: {
            "aws:SourceArn": $rule
          }
        }
      }
    ]
  }' > queue-policy.json
```

### Step 2 — Apply Policy

```bash
jq -n \
  --arg policy "$(jq -c . queue-policy.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json

aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 3 — Create Processing Rule Pattern

```bash
cat > rule-pattern.json <<'EOF'
{
  "source": ["com.lab08.payments"],
  "detail-type": ["PaymentCompleted"]
}
EOF
```

### Step 4 — Create Enabled Rule

```bash
aws events put-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --event-pattern file://rule-pattern.json \
  --state ENABLED \
  --description "Lab 08 payment event processing" \
  --region "$AWS_REGION" \
  > evidence/rule-created.json
```

### Step 5 — Verify Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-baseline.json
```

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-baseline.json
```

Expected:

```text
true
```

### Step 6 — Create Target Configuration

```bash
jq -n \
  --arg arn "$QUEUE_ARN" \
  --arg id "$TARGET_ID" \
  '[{
    Id: $id,
    Arn: $arn
  }]' > target.json
```

### Step 7 — Attach Target

```bash
aws events put-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --targets file://target.json \
  --region "$AWS_REGION" \
  > evidence/target-created.json
```

### Step 8 — Verify Target

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/target-created.json
```

Expected:

```text
true
```

### Step 9 — Retrieve Active Target

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/target-baseline.json
```

### Step 10 — Verify ARN

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [
    .Targets[]
    | select(.Arn == $queue)
  ]
  | length == 1
' evidence/target-baseline.json
```

Expected:

```text
true
```

---

## 16. Fault Injection — Create Archive With Incorrect Pattern

### Step 1 — Create Faulty Archive Pattern

```bash
cat > archive-pattern-faulty.json <<'EOF'
{
  "source": ["com.lab08.payments"],
  "detail-type": ["PaymentFailed"]
}
EOF
```

### Step 2 — Create Archive

```bash
aws events create-archive \
  --archive-name "$ARCHIVE_NAME" \
  --event-source-arn "$BUS_ARN" \
  --event-pattern file://archive-pattern-faulty.json \
  --retention-days 7 \
  --description "Lab 08 payment event archive" \
  --region "$AWS_REGION" \
  > evidence/archive-created.json
```

### Step 3 — Describe Archive

```bash
aws events describe-archive \
  --archive-name "$ARCHIVE_NAME" \
  --region "$AWS_REGION" \
  > evidence/archive-faulty.json
```

### Step 4 — Inspect Configuration

```bash
jq '{
  ArchiveName,
  ArchiveArn,
  EventSourceArn,
  EventPattern,
  State,
  RetentionDays,
  EventCount
}' evidence/archive-faulty.json
```

### Step 5 — Verify Faulty Pattern

```bash
jq -e '
  (.EventPattern | fromjson)["detail-type"]
  == ["PaymentFailed"]
' evidence/archive-faulty.json
```

Expected:

```text
true
```

### Important

The archive must be `ENABLED` before testing event retention.

If the archive is still `CREATING`, retrieve its state again.

### Fault Architecture

```text
PaymentCompleted Event
        |
        v
Archive Expects PaymentFailed
        |
        X
Pattern Does Not Match
        |
        v
Event Not Retained
```

---

## 17. Reproduce Archive Failure — PAY-8001

### Step 1 — Create Payment Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab08.payments",
    DetailType: "PaymentCompleted",
    Detail: ({
      payment_id: "PAY-8001",
      phase: "ARCHIVE_PATTERN_FAULT",
      status: "COMPLETED",
      amount: 125
    } | tojson),
    EventBusName: $bus
  }]' > event-8001.json
```

### Step 2 — Publish

```bash
aws events put-events \
  --entries file://event-8001.json \
  --region "$AWS_REGION" \
  > evidence/event-8001-publish.json
```

### Step 3 — Verify Publication

```bash
jq -e '
  .FailedEntryCount == 0
  and .Entries[0].EventId != null
' evidence/event-8001-publish.json
```

Expected:

```text
true
```

### Step 4 — Receive from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/event-8001-receive.json
```

### Step 5 — Verify PAY-8001

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(.detail.payment_id == "PAY-8001")
  ]
  | length > 0
' evidence/event-8001-receive.json
```

Expected:

```text
true
```

Repeat the receive command if necessary.

### Step 6 — Capture EventId

```bash
export EVENT_8001_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/event-8001-publish.json)
```

### Step 7 — Correlate and Delete

```bash
export RECEIPT_8001=$(jq -r \
  --arg id "$EVENT_8001_ID" '
  .Messages[]?
  | select((.Body | fromjson | .id) == $id)
  | .ReceiptHandle
' evidence/event-8001-receive.json)

test -n "$RECEIPT_8001" || {
  echo "PAY-8001 delivery not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$RECEIPT_8001" \
  --region "$AWS_REGION"
```

### Step 8 — Create Pattern Test Event

```bash
jq -n \
  --arg account "$ACCOUNT_ID" \
  --arg region "$AWS_REGION" \
  '{
    version: "0",
    id: "11111111-2222-3333-4444-555555555555",
    source: "com.lab08.payments",
    "detail-type": "PaymentCompleted",
    account: $account,
    time: "2026-12-04T15:00:00Z",
    region: $region,
    resources: [],
    detail: {
      payment_id: "PAY-8001",
      phase: "ARCHIVE_PATTERN_FAULT",
      status: "COMPLETED",
      amount: 125
    }
  }' > test-event.json
```

### Step 9 — Test Faulty Archive Pattern

```bash
aws events test-event-pattern \
  --event-pattern file://archive-pattern-faulty.json \
  --event file://test-event.json \
  --region "$AWS_REGION" \
  > evidence/archive-pattern-test-faulty.json
```

### Step 10 — Verify Pattern Mismatch

```bash
jq -e '.Result == false' \
  evidence/archive-pattern-test-faulty.json
```

Expected:

```text
true
```

### Fault Result

| Check | Expected |
|---|---|
| PutEvents | Successful |
| Processing Rule | ENABLED |
| Live SQS Delivery | Successful |
| Archive State | ENABLED |
| Archive Pattern | Incorrect |
| Archive Pattern Test | false |
| PAY-8001 Archived | No |

### Important Evidence Limitation

Archive event counts can take up to 24 hours to reconcile.

An immediate `EventCount` value of zero does not independently prove that a particular event wasn't archived.

The strongest evidence here is the archive's active event pattern and its failed `TestEventPattern` result.

---

## 18. Remediation — Correct the Archive Pattern

### Step 1 — Create Healthy Archive Pattern

```bash
cat > archive-pattern-healthy.json <<'EOF'
{
  "source": ["com.lab08.payments"],
  "detail-type": ["PaymentCompleted"]
}
EOF
```

### Step 2 — Test Healthy Pattern

```bash
aws events test-event-pattern \
  --event-pattern file://archive-pattern-healthy.json \
  --event file://test-event.json \
  --region "$AWS_REGION" \
  > evidence/archive-pattern-test-healthy.json
```

### Step 3 — Verify Match

```bash
jq -e '.Result == true' \
  evidence/archive-pattern-test-healthy.json
```

Expected:

```text
true
```

### Step 4 — Update Archive

```bash
aws events update-archive \
  --archive-name "$ARCHIVE_NAME" \
  --event-pattern file://archive-pattern-healthy.json \
  --description "Corrected Lab 08 payment archive" \
  --region "$AWS_REGION" \
  > evidence/archive-updated.json
```

### Step 5 — Retrieve Archive

```bash
aws events describe-archive \
  --archive-name "$ARCHIVE_NAME" \
  --region "$AWS_REGION" \
  > evidence/archive-recovered.json
```

### Step 6 — Verify Updated Configuration

```bash
jq -e '
  .State == "ENABLED"
  and (.EventPattern | fromjson)["detail-type"]
      == ["PaymentCompleted"]
' evidence/archive-recovered.json
```

Expected:

```text
true
```

If the archive is still `UPDATING`, repeat the describe operation after the update completes.

### Remediation Result

The archive is now configured to retain future matching `PaymentCompleted` events.

### Important

This does not retroactively archive PAY-8001.

---

## 19. Fault Injection — Disable the Processing Rule

### Objective

Simulate an outage by disabling the rule while leaving the EventBridge bus and archive enabled.

### Step 1 — Disable Rule

```bash
aws events disable-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Step 2 — Verify State

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-disabled.json
```

```bash
jq -e '.State == "DISABLED"' \
  evidence/rule-disabled.json
```

Expected:

```text
true
```

### Step 3 — Check Archive Remains Enabled

```bash
aws events describe-archive \
  --archive-name "$ARCHIVE_NAME" \
  --region "$AWS_REGION" \
  > evidence/archive-during-outage.json
```

```bash
jq -e '.State == "ENABLED"' \
  evidence/archive-during-outage.json
```

Expected:

```text
true
```

### Fault Architecture

```text
EventBridge Bus
       |
       +------------------+
       |                  |
       v                  v
Processing Rule       Event Archive
  DISABLED               ENABLED
       |                  |
       X                  v
No Live Delivery     Events Retained
```

Allow the rule-state change to propagate before publishing the outage event.

---

## 20. Reproduce the Processing Outage — PAY-8002

### Step 1 — Record Replay Start Boundary

```bash
export REPLAY_START=$(date -u -d '2 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

printf '%s\n' "$REPLAY_START" \
  > evidence/replay-start.txt
```

### Step 2 — Create PAY-8002

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab08.payments",
    DetailType: "PaymentCompleted",
    Detail: ({
      payment_id: "PAY-8002",
      phase: "PROCESSING_OUTAGE",
      status: "COMPLETED",
      amount: 249
    } | tojson),
    EventBusName: $bus
  }]' > event-8002.json
```

### Step 3 — Publish During Outage

```bash
aws events put-events \
  --entries file://event-8002.json \
  --region "$AWS_REGION" \
  > evidence/event-8002-publish.json
```

### Step 4 — Verify Publication

```bash
jq -e '
  .FailedEntryCount == 0
  and .Entries[0].EventId != null
' evidence/event-8002-publish.json
```

Expected:

```text
true
```

### Step 5 — Record Replay End Boundary

Capture an end time after publishing the event:

```bash
export REPLAY_END=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')

printf '%s\n' "$REPLAY_END" \
  > evidence/replay-end.txt
```

### Step 6 — Verify Replay Window

```bash
echo "$REPLAY_START"
echo "$REPLAY_END"

export START_EPOCH=$(date -u -d "$REPLAY_START" +%s)
export END_EPOCH=$(date -u -d "$REPLAY_END" +%s)

test "$START_EPOCH" -lt "$END_EPOCH" || {
  echo "Invalid replay window."
  exit 1
}
```

### Step 7 — Check Main Queue

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/event-8002-live-check.json
```

### Step 8 — Verify No Live PAY-8002 Observed

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson?
    | select(.detail.payment_id == "PAY-8002")
  ]
  | length == 0
' evidence/event-8002-live-check.json
```

Expected:

```text
true
```

### Step 9 — Inspect Archive

```bash
aws events describe-archive \
  --archive-name "$ARCHIVE_NAME" \
  --region "$AWS_REGION" \
  > evidence/archive-after-outage.json
```

```bash
jq '{
  ArchiveName,
  State,
  EventPattern,
  EventCount,
  RetentionDays
}' evidence/archive-after-outage.json
```

### Fault Findings

| Component | Expected |
|---|---|
| Event Bus | Available |
| Processing Rule | DISABLED |
| Archive | ENABLED |
| Archive Pattern | Correct |
| PAY-8002 Publication | Successful |
| Live SQS Delivery | Not observed |
| Archive Retention | Expected after ingestion |

### Important

A disabled processing rule doesn't prevent an independently configured archive from retaining matching events from the same source bus.

An empty SQS poll alone does not prove delivery failure. Confirm the rule state and archive configuration.

---

## 21. Investigate the Outage

### Step 1 — Retrieve Rule Configuration

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/outage-rule-investigation.json
```

### Step 2 — Retrieve Archive Configuration

```bash
aws events describe-archive \
  --archive-name "$ARCHIVE_NAME" \
  --region "$AWS_REGION" \
  > evidence/outage-archive-investigation.json
```

### Step 3 — Inspect Rule State

```bash
jq '{
  Name,
  State,
  EventPattern
}' evidence/outage-rule-investigation.json
```

### Step 4 — Inspect Archive State

```bash
jq '{
  ArchiveName,
  State,
  EventPattern
}' evidence/outage-archive-investigation.json
```

### Step 5 — Verify Conditions

```bash
jq -e '.State == "DISABLED"' \
  evidence/outage-rule-investigation.json
```

```bash
jq -e '.State == "ENABLED"' \
  evidence/outage-archive-investigation.json
```

Expected:

```text
true
true
```

### Step 6 — Compare Rule and Archive Patterns

```bash
jq -r '.EventPattern' \
  evidence/outage-rule-investigation.json | jq .
```

```bash
jq -r '.EventPattern' \
  evidence/outage-archive-investigation.json | jq .
```

Both should target `PaymentCompleted` events.

### Investigation Summary

| Check | Finding |
|---|---|
| Event Bus | Healthy |
| Rule State | DISABLED |
| Rule Pattern | Correct |
| SQS Target | Exists |
| SQS Permissions | Correct |
| Archive | ENABLED |
| Archive Pattern | Correct |
| Root Cause | Disabled processing rule |

### Root Cause

The application-processing rule was disabled during the outage.

The archive continued to retain matching events independently.

---

## 22. Restore the Processing Rule

### Step 1 — Enable Rule

```bash
aws events enable-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Step 2 — Describe Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-restored.json
```

### Step 3 — Verify Enabled State

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-restored.json
```

Expected:

```text
true
```

### Important

Enabling the rule restores processing for new matching events.

It does not automatically deliver events that arrived while the rule was disabled.

Historical recovery requires replaying the archived events.

---

## 23. Verify Live Delivery Recovery — PAY-8003

### Step 1 — Create Recovery Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab08.payments",
    DetailType: "PaymentCompleted",
    Detail: ({
      payment_id: "PAY-8003",
      phase: "LIVE_RECOVERY",
      status: "COMPLETED",
      amount: 315
    } | tojson),
    EventBusName: $bus
  }]' > event-8003.json
```

### Step 2 — Publish

```bash
aws events put-events \
  --entries file://event-8003.json \
  --region "$AWS_REGION" \
  > evidence/event-8003-publish.json
```

### Step 3 — Verify Publication

```bash
jq -e '
  .FailedEntryCount == 0
  and .Entries[0].EventId != null
' evidence/event-8003-publish.json
```

Expected:

```text
true
```

### Step 4 — Receive from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/event-8003-receive.json
```

### Step 5 — Verify PAY-8003

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .detail.payment_id == "PAY-8003"
        and .detail.phase == "LIVE_RECOVERY"
      )
  ]
  | length > 0
' evidence/event-8003-receive.json
```

Expected:

```text
true
```

Repeat the receive operation if necessary.

### Step 6 — Correlate EventId

```bash
export EVENT_8003_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/event-8003-publish.json)
```

### Step 7 — Delete Verified Message

```bash
export RECEIPT_8003=$(jq -r \
  --arg id "$EVENT_8003_ID" '
  .Messages[]?
  | select((.Body | fromjson | .id) == $id)
  | .ReceiptHandle
' evidence/event-8003-receive.json)

test -n "$RECEIPT_8003" || {
  echo "PAY-8003 not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$RECEIPT_8003" \
  --region "$AWS_REGION"
```

### Live Recovery Result

The processing rule successfully delivers new events again.

PAY-8002 still needs historical recovery.

---

## 24. Prepare the Archive Replay

### Important AWS Behavior

AWS recommends allowing approximately 10 minutes for archived events to become available for replay.

Archive statistics may also take up to 24 hours to reconcile.

Do not use an immediately reported archive count as proof that PAY-8002 is available.

### Step 1 — Restore Replay Boundaries

```bash
export REPLAY_START=$(cat evidence/replay-start.txt)

export REPLAY_END=$(cat evidence/replay-end.txt)
```

### Step 2 — Validate Time Window

```bash
export START_EPOCH=$(date -u -d "$REPLAY_START" +%s)

export END_EPOCH=$(date -u -d "$REPLAY_END" +%s)

test "$START_EPOCH" -lt "$END_EPOCH" || {
  echo "Invalid replay time window."
  exit 1
}
```

### Step 3 — Check Archive Ingestion Window

```bash
export NOW_EPOCH=$(date -u +%s)

if (( NOW_EPOCH - END_EPOCH < 600 )); then
  echo "Archive window is still recent."
  echo "Allow approximately 10 minutes before replay."
else
  echo "Recommended archive ingestion interval has passed."
fi
```

### Step 4 — Confirm Archive Is Enabled

```bash
aws events describe-archive \
  --archive-name "$ARCHIVE_NAME" \
  --region "$AWS_REGION" \
  > evidence/archive-before-replay.json
```

```bash
jq -e '.State == "ENABLED"' \
  evidence/archive-before-replay.json
```

Expected:

```text
true
```

### Step 5 — Create Replay Destination

We restrict replay to the processing rule used in this lab.

```bash
jq -n \
  --arg bus "$BUS_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Arn: $bus,
    FilterArns: [$rule]
  }' > replay-destination.json
```

### Step 6 — Verify Destination

```bash
jq . replay-destination.json
```

### Replay Destination

```text
Archive
   |
   v
Original Event Bus
   |
   v
Specified Processing Rule
   |
   v
SQS Payment Queue
```

### Security Consideration

Restricting replay to selected rules reduces the chance of triggering unrelated application workflows.

---

## 25. Start and Monitor the Replay

### Step 1 — Start Replay

```bash
aws events start-replay \
  --replay-name "$REPLAY_NAME" \
  --event-source-arn "$ARCHIVE_ARN" \
  --event-start-time "$REPLAY_START" \
  --event-end-time "$REPLAY_END" \
  --destination file://replay-destination.json \
  --description "Recover payment event missed during rule outage" \
  --region "$AWS_REGION" \
  > evidence/replay-started.json
```

### Step 2 — Inspect Response

```bash
jq . evidence/replay-started.json
```

### Step 3 — Describe Replay

```bash
aws events describe-replay \
  --replay-name "$REPLAY_NAME" \
  --region "$AWS_REGION" \
  > evidence/replay-status.json
```

### Step 4 — Inspect State

```bash
jq '{
  ReplayName,
  State,
  StateReason,
  EventSourceArn,
  EventStartTime,
  EventEndTime,
  EventLastReplayedTime,
  Destination
}' evidence/replay-status.json
```

### Replay States

| State | Meaning |
|---|---|
| STARTING | Replay initialization |
| RUNNING | Replay is processing events |
| COMPLETED | Replay operation finished |
| FAILED | Replay failed |
| CANCELLING | Cancellation in progress |
| CANCELLED | Replay cancelled |

### Step 5 — Check Replay State

```bash
aws events describe-replay \
  --replay-name "$REPLAY_NAME" \
  --query '{
    State:State,
    StateReason:StateReason,
    EventLastReplayedTime:EventLastReplayedTime
  }' \
  --region "$AWS_REGION"
```

### Important

A replay processes archived events according to the selected event-time window.

Original event ordering is not guaranteed.

A `COMPLETED` state indicates that the replay operation finished. It does not independently prove downstream application success.

---

## 26. Verify Historical Recovery — PAY-8002

### Step 1 — Receive Replayed Events

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/replay-receive.json
```

Repeat the receive operation as needed while the replay is running.

### Step 2 — Inspect Message Bodies

```bash
jq '.Messages[]?.Body | fromjson' \
  evidence/replay-receive.json
```

### Step 3 — Verify PAY-8002

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .detail.payment_id == "PAY-8002"
        and .detail.phase == "PROCESSING_OUTAGE"
      )
  ]
  | length > 0
' evidence/replay-receive.json
```

Expected:

```text
true
```

### Step 4 — Inspect Replay Metadata

```bash
jq '
  .Messages[]?
  | .Body | fromjson
  | select(.detail.payment_id == "PAY-8002")
  | {
      id,
      source,
      "detail-type": .["detail-type"],
      "replay-name": .["replay-name"],
      detail
    }
' evidence/replay-receive.json
```

### Step 5 — Verify Replay Marker

```bash
jq -e \
  --arg name "$REPLAY_NAME" '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .detail.payment_id == "PAY-8002"
        and .["replay-name"] == $name
      )
  ]
  | length > 0
' evidence/replay-receive.json
```

Expected:

```text
true
```

### Step 6 — Delete Verified Message

```bash
export REPLAY_RECEIPT=$(jq -r \
  --arg name "$REPLAY_NAME" '
  .Messages[]?
  | select(
      (.Body | fromjson | .detail.payment_id) == "PAY-8002"
      and (.Body | fromjson | .["replay-name"]) == $name
    )
  | .ReceiptHandle
' evidence/replay-receive.json)

test -n "$REPLAY_RECEIPT" || {
  echo "PAY-8002 replay not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$REPLAY_RECEIPT" \
  --region "$AWS_REGION"
```

### Step 7 — Verify Replay Completion

```bash
aws events describe-replay \
  --replay-name "$REPLAY_NAME" \
  --region "$AWS_REGION" \
  > evidence/replay-final.json
```

```bash
jq '{
  ReplayName,
  State,
  StateReason,
  EventLastReplayedTime
}' evidence/replay-final.json
```

Expected final state:

```text
COMPLETED
```

### Recovery Verification Matrix

| Event | Live Rule | Archive | SQS Result |
|---|---|---|---|
| PAY-8001 | ENABLED | Wrong filter | Delivered live; not archived |
| PAY-8002 | DISABLED | Correct filter | Not delivered live |
| PAY-8003 | ENABLED | Correct filter | Delivered live |
| PAY-8002 Replay | ENABLED | Archived event | Recovered through replay |

### Key Recovery Principle

Use a stable business identifier, such as `payment_id`, to identify duplicate or recovered events.

Do not depend exclusively on the EventBridge envelope ID for application-level deduplication.

---

## 27. Root Cause Analysis and Production Troubleshooting

### Root Cause A — Archive Pattern Failure

**Why 1:** Why wasn't PAY-8001 archived?

The archive's event pattern did not match the event.

**Why 2:** Why didn't the pattern match?

The archive expected `PaymentFailed`, but the event type was `PaymentCompleted`.

**Why 3:** Why did SQS still receive it?

The processing rule had a separate, correct pattern.

**Why 4:** Why was the archive issue difficult to detect?

Live delivery success doesn't confirm archival retention, and archive statistics can be delayed.

**Why 5:** How can we prevent it?

Test archive event patterns during deployment and verify disaster recovery configurations.

### Root Cause B — Processing Outage

**Why 1:** Why didn't PAY-8002 reach SQS?

The processing rule was disabled.

**Why 2:** Why was the rule disabled?

A controlled deployment failure was simulated.

**Why 3:** Why was recovery possible?

The archive remained enabled and was configured to retain matching payment events.

**Why 4:** Why wasn't enabling the rule enough?

Enabling the rule restores future event processing but does not automatically replay historical events.

**Why 5:** What resolved the issue?

The rule was enabled, its live delivery verified, and the archived event replayed through the original event bus.

### Troubleshooting Decision Tree

```text
Payment Event Missing
         |
         v
Verify PutEvents
         |
         v
Inspect EventBridge Rule
         |
    +----+----+
    |         |
 DISABLED   ENABLED
    |         |
    v         v
Enable Rule  Check Pattern / Target
    |
    v
Was Historical Event Archived?
    |
 +--+--+
 |     |
No    Yes
 |     |
 v     v
Use Other  Check Archive State
Durable        |
Source         v
          Check Replay Window
               |
               v
          Start Replay
               |
               v
          DescribeReplay
               |
               v
          Verify SQS Message
```

### Common Replay Problems

| Symptom | Possible Cause |
|---|---|
| Archive EventCount zero | Statistics delay or no matching events |
| Archive pattern mismatch | Wrong event filter |
| Replay returns validation error | Invalid time window or destination |
| Replay status FAILED | Replay configuration or service problem |
| Replay COMPLETED, no SQS message | Empty time window, missing archive event, rule or target issue |
| No live processing | Rule disabled |
| Duplicate payment messages | Replay or at-least-once event processing |
| Unexpected rule triggered | Replay destination filtering |
| Archive unavailable | Archive disabled, updating, or deleted |

---

## 28. Cloud Security, Cost Management, and Cleanup

### Cloud Security Engineering Considerations

**Least Privilege:** Grant archive modification and replay permissions only to authorized engineers and automation.

**Replay Authorization:** Restrict `events:StartReplay` because replaying business events may trigger real application actions.

**Idempotency:** Payment processing must prevent duplicate charges or state changes when historical events are replayed.

**Archive Retention:** Choose retention settings based on recovery objectives, cost, and compliance requirements.

**Encryption:** Apply appropriate encryption and KMS controls to retained event data.

**Auditability:** Monitor changes such as `CreateArchive`, `UpdateArchive`, `DisableRule`, `EnableRule`, and `StartReplay`.

**Sensitive Data:** Avoid retaining payment credentials, secrets, and unnecessary personal data in archived events.

**Replay Scope:** Use `FilterArns` to restrict replay to approved rules.

**Recovery Testing:** Test archive and replay workflows regularly with nonproduction events.

### Cost Considerations

| Resource | Potential Charges |
|---|---|
| EventBridge custom bus | Event ingestion |
| EventBridge archive | Storage and archive processing |
| EventBridge replay | Replayed events |
| SQS | Requests and storage |
| CloudWatch | Applicable monitoring |

### Save Environment Variables

```bash
cat > lab08-resources.env <<EOF
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export ACCOUNT_ID="$ACCOUNT_ID"
export BUS_NAME="$BUS_NAME"
export BUS_ARN="$BUS_ARN"
export RULE_NAME="$RULE_NAME"
export RULE_ARN="$RULE_ARN"
export QUEUE_NAME="$QUEUE_NAME"
export QUEUE_ARN="$QUEUE_ARN"
export QUEUE_URL="$QUEUE_URL"
export ARCHIVE_NAME="$ARCHIVE_NAME"
export ARCHIVE_ARN="$ARCHIVE_ARN"
export REPLAY_NAME="$REPLAY_NAME"
export TARGET_ID="$TARGET_ID"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab08-resources.env
```

Restore in a new WSL2 terminal:

```bash
source lab08-resources.env

export REPLAY_START=$(cat evidence/replay-start.txt)
export REPLAY_END=$(cat evidence/replay-end.txt)
```

### Cleanup Step 1 — Verify Replay State

```bash
aws events describe-replay \
  --replay-name "$REPLAY_NAME" \
  --query '{State:State,StateReason:StateReason}' \
  --region "$AWS_REGION"
```

If replay is still active, do not delete the archive.

If cancellation is intentionally required:

```bash
aws events cancel-replay \
  --replay-name "$REPLAY_NAME" \
  --region "$AWS_REGION"
```

Confirm the replay reaches a terminal state before continuing.

### Cleanup Step 2 — Verify Resource Ownership

Check the event bus tag:

```bash
aws events list-tags-for-resource \
  --resource-arn "$BUS_ARN" \
  --region "$AWS_REGION"
```

Check the queue tag:

```bash
aws sqs list-queue-tags \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

Confirm:

```text
Project = EventBridge-Troubleshooting-Lab08
```

### Cleanup Step 3 — Save Archive Evidence

```bash
aws events describe-archive \
  --archive-name "$ARCHIVE_NAME" \
  --region "$AWS_REGION" \
  > evidence/archive-final.json
```

### Cleanup Step 4 — Delete Archive

Only after required events have been recovered:

```bash
aws events delete-archive \
  --archive-name "$ARCHIVE_NAME" \
  --region "$AWS_REGION"
```

Deleting an archive removes its retained data. Do not do this to a production archive without understanding the retention and recovery implications.

### Cleanup Step 5 — Remove Target

```bash
aws events remove-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --ids "$TARGET_ID" \
  --region "$AWS_REGION" \
  > evidence/target-removed.json
```

Verify:

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/target-removed.json
```

Expected:

```text
true
```

### Cleanup Step 6 — Delete Rule

```bash
aws events delete-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Cleanup Step 7 — Delete Event Bus

```bash
aws events delete-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Cleanup Step 8 — Delete SQS Queue

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Cleanup Step 9 — Verify Deletion

```bash
aws events describe-archive \
  --archive-name "$ARCHIVE_NAME" \
  --region "$AWS_REGION"
```

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

Expected: resource-not-found responses after deletion is processed.

### Cleanup Summary

| Resource | Expected State |
|---|---|
| EventBridge Archive | Deleted |
| EventBridge Rule | Deleted |
| EventBridge Bus | Deleted |
| SQS Target | Removed |
| SQS Queue | Deleted |
| Archived Data | Deleted with archive |
| Replay Metadata | Subject to AWS retention behavior |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Result |
|---|---|
| Incident ID | INC-EB-008 |
| Primary Service | EventBridge |
| Supporting Service | SQS |
| Recovery Mechanism | Archive and Replay |
| Incident A | Archive pattern mismatch |
| Incident B | Disabled processing rule |
| Original Archive Pattern | PaymentFailed |
| Correct Archive Pattern | PaymentCompleted |
| Missed Event | PAY-8002 |
| Live Recovery | PAY-8003 |
| Historical Recovery | PAY-8002 Replay |
| Remediation | Update archive and enable rule |
| Verification | SQS receipt and replay metadata |
| Incident Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured WSL2 and AWS CLI |
| Event Bus | Created custom bus |
| SQS | Created target queue |
| Rule | Configured payment processing |
| Archive | Created faulty archive |
| Fault A | Incorrect archive pattern |
| Investigation | Tested event pattern |
| Remediation A | Corrected archive filter |
| Fault B | Disabled processing rule |
| Outage Event | Published PAY-8002 |
| Investigation | Verified archive enabled, rule disabled |
| Remediation B | Enabled processing rule |
| Live Recovery | Delivered PAY-8003 |
| Replay Preparation | Validated time window and archive |
| Replay | Started historical recovery |
| Verification | Recovered PAY-8002 in SQS |
| Cleanup | Removed temporary resources |

This is a simulated troubleshooting timeline, not a set of recorded production timestamps.

### Interview Questions and Answers

**Q1. What is EventBridge Archive?**

A service feature that retains matching events from an EventBridge bus for later replay.

**Q2. What is EventBridge Replay?**

A mechanism for resending archived events to their original event bus.

**Q3. What is the difference between an archive and a DLQ?**

An archive retains matching events from the bus, while a target DLQ preserves eligible failed deliveries.

**Q4. Can an archive retain events when a processing rule is disabled?**

Yes. The archive is configured independently of the processing rule.

**Q5. Why might an archive miss an event?**

Its event pattern may not match, the archive may not be active, or another archival issue may exist.

**Q6. Does updating the archive pattern recover older excluded events?**

No.

**Q7. Why might EventCount report zero immediately after events are published?**

Archive statistics can have delayed reconciliation.

**Q8. Why should engineers allow time before replaying?**

Archived events may not become available for replay immediately after ingestion.

**Q9. What is EventStartTime?**

The beginning of the selected replay event-time range.

**Q10. What is EventEndTime?**

The end of the selected replay event-time range.

**Q11. What is FilterArns?**

A replay destination setting that restricts delivery to specific EventBridge rules.

**Q12. Can archived events be replayed to an unrelated event bus?**

No. A standard EventBridge replay uses the event bus associated with the archive.

**Q13. How do you identify a replayed event?**

Inspect the `replay-name` metadata field.

**Q14. Are replayed events automatically rearchived?**

EventBridge prevents replayed events from being archived again by its archive mechanism.

**Q15. Does replay completion prove a payment was processed?**

No. Downstream application processing must be verified separately.

**Q16. Why is idempotency important?**

Replayed events can cause duplicate business actions if consumers are not designed to handle them.

**Q17. Why should a replay have a narrow time window?**

It reduces unnecessary event processing and the risk of replaying unrelated historical events.

**Q18. How can a disabled rule be diagnosed?**

Use `aws events describe-rule` to inspect its state.

**Q19. What should happen before deleting an archive?**

Verify required historical events have been recovered and retention requirements have been satisfied.

**Q20. How would you describe this incident during a Cloud Engineering interview?**

I configured a custom EventBridge bus, a payment-processing rule, an SQS target, and an EventBridge archive.

I deliberately misconfigured the archive event pattern and verified that live payment events were delivered but did not match the archive's retention filter.

I used TestEventPattern to identify the mismatch and corrected the archive configuration.

Next, I disabled the processing rule to simulate an outage, published PAY-8002, and verified that the archive remained enabled while live delivery was unavailable.

I restored the rule and verified normal delivery with PAY-8003.

I then selected the historical time window, initiated EventBridge Replay, monitored its execution state, and verified that PAY-8002 reached SQS with replay metadata.

This demonstrated EventBridge disaster recovery, event retention troubleshooting, replay validation, and reliable cloud architecture practices.

---

## 30. Repository Structure, Lessons Learned, and Final Outcome

### Repository Structure

```text
aws-eventbridge-troubleshooting-labs/
│
├── README.md
│
├── 01-eventbridge-rule-not-triggering/
│   └── README.md
│
├── 02-incorrect-event-pattern/
│   └── README.md
│
├── 03-target-invocation-failure/
│   └── README.md
│
├── 04-eventbridge-schedule-failure/
│   └── README.md
│
├── 05-eventbridge-to-lambda-permission-error/
│   └── README.md
│
├── 06-eventbridge-to-sqs-failure/
│   └── README.md
│
├── 07-dead-letter-queue-configuration/
│   └── README.md
│
├── 08-event-archive-and-replay-troubleshooting/
│   ├── README.md
│   ├── .gitignore
│   ├── rule-pattern.json
│   ├── archive-pattern-faulty.json
│   ├── archive-pattern-healthy.json
│   ├── test-event.json
│   ├── event-8001.json
│   ├── event-8002.json
│   ├── event-8003.json
│   ├── queue-policy.json
│   ├── queue-attributes.json
│   ├── target.json
│   ├── replay-destination.json
│   ├── lab08-resources.env
│   │
│   └── evidence/
│       ├── bus-created.json
│       ├── bus-baseline.json
│       ├── queue-created.json
│       ├── queue-baseline.json
│       ├── queue-policy-baseline.json
│       ├── rule-created.json
│       ├── rule-baseline.json
│       ├── target-created.json
│       ├── target-baseline.json
│       ├── archive-created.json
│       ├── archive-faulty.json
│       ├── event-8001-publish.json
│       ├── event-8001-receive.json
│       ├── archive-pattern-test-faulty.json
│       ├── archive-pattern-test-healthy.json
│       ├── archive-updated.json
│       ├── archive-recovered.json
│       ├── rule-disabled.json
│       ├── archive-during-outage.json
│       ├── replay-start.txt
│       ├── replay-end.txt
│       ├── event-8002-publish.json
│       ├── event-8002-live-check.json
│       ├── archive-after-outage.json
│       ├── outage-rule-investigation.json
│       ├── outage-archive-investigation.json
│       ├── rule-restored.json
│       ├── event-8003-publish.json
│       ├── event-8003-receive.json
│       ├── archive-before-replay.json
│       ├── replay-started.json
│       ├── replay-status.json
│       ├── replay-receive.json
│       ├── replay-final.json
│       ├── archive-final.json
│       └── target-removed.json
│
├── 09-eventbridge-cross-account-event-failure/
└── 10-eventbridge-pipes-processing-failure/
```

### Recommended Public GitHub Structure

```text
08-event-archive-and-replay-troubleshooting/
├── README.md
├── .gitignore
├── rule-pattern.json
├── archive-pattern-faulty.json
├── archive-pattern-healthy.json
├── test-event.json
├── event-8001.json
├── event-8002.json
└── event-8003.json
```

Generated account-specific configurations and private incident evidence are excluded from public Git by default.

The README contains the commands needed to recreate them.

### Skills Demonstrated

- EventBridge custom event buses.
- EventBridge processing rules.
- Event pattern matching.
- SQS target integration.
- EventBridge Archive.
- Archive event patterns.
- Archive retention.
- Archive updates.
- EventBridge Replay.
- Replay time windows.
- Replay destination filtering.
- Replay metadata inspection.
- Replay execution monitoring.
- EventId correlation.
- AWS CLI v2.
- WSL2 Ubuntu.
- Bash scripting.
- jq JSON processing.
- Controlled fault injection.
- Root cause investigation.
- Disaster recovery.
- Event-driven application resilience.
- Cloud Security Engineering.
- AWS resource cleanup.

### Lessons Learned

This lab demonstrates two important failure scenarios in EventBridge-based applications.

The first failure was an incorrect archive event pattern.

Although the EventBridge processing rule delivered PAY-8001 successfully, the archive did not match that event.

We investigated the archive configuration using AWS CLI and TestEventPattern.

After correcting the archive filter, we simulated a second incident by disabling the processing rule.

PAY-8002 was published during the outage and was eligible for archive retention.

We restored the processing rule and verified live delivery using PAY-8003.

Next, we selected the historical event-time window and initiated EventBridge Replay.

We monitored replay execution and verified successful downstream recovery using SQS.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-EB-008 |
| Scenario | Archive and Replay Troubleshooting |
| Event Bus | eb-lab08-payment-bus |
| Processing Rule | eb-lab08-payment-rule |
| SQS Queue | eb-lab08-payment-queue |
| Archive | eb-lab08-payment-archive |
| Replay | eb-lab08-payment-replay |
| Archive Fault | Incorrect PaymentFailed filter |
| First Event | PAY-8001 |
| First Finding | Delivered live but excluded from archive |
| Archive Remediation | Corrected PaymentCompleted filter |
| Outage Fault | Disabled processing rule |
| Missed Event | PAY-8002 |
| Live Recovery | PAY-8003 |
| Historical Recovery | PAY-8002 Replay |
| Replay Destination | Original event bus |
| Replay Scope | Selected processing rule |
| Verification | SQS receipt and replay metadata |
| Security Review | Covered |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon EventBridge Archive and Replay provide important disaster recovery capabilities for event-driven applications.

However, archive filters, processing rule states, replay windows, and downstream permissions must all be configured correctly.

An archive cannot recover events that it never retained, and successfully completing a replay operation does not automatically prove that a downstream application processed the event.

Cloud Engineers and Cloud Security Engineers should validate archive patterns, monitor event-processing availability, maintain safe replay procedures, and design consumers for idempotent processing.

**Key Takeaway:** EventBridge archives help recover historical events only when those events were successfully retained. Always verify archive patterns, replay time windows, rule state, and downstream message delivery.

---

## Official AWS Documentation

- [Amazon EventBridge User Guide](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-what-is.html)
- [Archiving and Replaying Events](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-archive.html)
- [Creating Event Archives](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-archive-event.html)
- [Creating Event Replays](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-replay-archived-event.html)
- [EventBridge Archive and Replay Tutorial](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-tutorial-archive-replay.html)
- [AWS CLI — CreateArchive](https://docs.aws.amazon.com/cli/latest/reference/events/create-archive.html)
- [AWS CLI — UpdateArchive](https://docs.aws.amazon.com/cli/latest/reference/events/update-archive.html)
- [AWS CLI — DescribeArchive](https://docs.aws.amazon.com/cli/latest/reference/events/describe-archive.html)
- [AWS CLI — StartReplay](https://docs.aws.amazon.com/cli/latest/reference/events/start-replay.html)
- [AWS CLI — DescribeReplay](https://docs.aws.amazon.com/cli/latest/reference/events/describe-replay.html)
- [AWS CLI — DisableRule](https://docs.aws.amazon.com/cli/latest/reference/events/disable-rule.html)
- [AWS CLI — EnableRule](https://docs.aws.amazon.com/cli/latest/reference/events/enable-rule.html)
- [EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)