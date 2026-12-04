# Lab 06 — Amazon EventBridge to SQS Failure

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to investigate and resolve an Amazon EventBridge-to-SQS delivery failure caused by an incorrect SQS resource-based policy.

Amazon EventBridge enables applications to exchange events without requiring tightly coupled services. An EventBridge rule evaluates events against an event pattern and forwards matching events to supported targets, including Amazon SQS.

However, an event can be accepted by EventBridge and match an enabled rule while still failing to reach its destination.

Common causes of EventBridge-to-SQS failures include:

- Incorrect SQS resource-based policies.
- Missing `sqs:SendMessage` permissions.
- Incorrect `aws:SourceArn` conditions.
- Incorrect AWS service principals.
- Nonexistent SQS queues.
- Incorrect queue ARNs.
- AWS KMS permission failures.
- EventBridge target misconfigurations.
- FIFO queue configuration errors.

In this lab, we create a custom EventBridge event bus, an enabled rule, a primary SQS queue, and an EventBridge diagnostic dead-letter queue (DLQ).

First, we establish a healthy baseline by publishing an order-created event and verifying its arrival in SQS.

Next, we deliberately modify the SQS resource policy so its `aws:SourceArn` condition references the wrong EventBridge rule.

Although the actual rule continues matching events, the queue policy no longer authorizes that rule to send messages.

We investigate the resulting failure using AWS CLI, SQS policies, EventBridge target configuration, CloudWatch metrics, and diagnostic DLQ records.

Finally, we restore the correct resource policy, verify successful event delivery, preserve the investigation evidence, and delete the temporary AWS resources.

**Primary Learning Outcome:** Learn how to distinguish EventBridge rule-matching problems from SQS resource-policy authorization failures and troubleshoot them using production-style evidence.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-EB-006 |
| Incident Name | EventBridge to SQS Failure |
| Difficulty | Intermediate |
| Primary AWS Service | Amazon EventBridge |
| Target Service | Amazon SQS |
| Monitoring | Amazon CloudWatch |
| Security | AWS IAM and resource-based policies |
| Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| Event Bus | `eb-lab06-order-bus` |
| Rule | `eb-lab06-order-rule` |
| Main Queue | `eb-lab06-order-queue` |
| Diagnostic DLQ | `eb-lab06-eventbridge-dlq` |
| Target ID | `OrderQueueTarget` |
| Source | `com.lab06.orders` |
| Detail Type | `OrderCreated` |
| Baseline Event | ORD-6001 |
| Fault Event | ORD-6002 |
| Recovery Event | ORD-6003 |
| Fault Injection | Incorrect `aws:SourceArn` |
| Wrong Rule | `eb-lab06-wrong-rule` |
| Expected Failure | SQS authorization denied |
| Root Cause | Incorrect SQS resource policy |
| Remediation | Restore correct SourceArn |
| Verification | SQS receipt and EventId correlation |
| Project Tag | `EventBridge-Troubleshooting-Lab06` |

### Incident Classification

**Category:** Event-Driven Application Integration Failure

**Failure Type:** Resource-Based Authorization Failure

**Affected Component:** Amazon SQS Queue Policy

**Potential Business Impact:** Order events are accepted by EventBridge but fail to reach downstream consumers.

---

## 02. Learning Objectives

This lab covers:

1. EventBridge custom event buses.
2. EventBridge event patterns.
3. EventBridge rules.
4. EventBridge targets.
5. Amazon SQS Standard queues.
6. SQS queue ARNs and URLs.
7. SQS resource-based policies.
8. AWS service principals.
9. `events.amazonaws.com`.
10. `sqs:SendMessage`.
11. `aws:SourceArn`.
12. `ArnEquals` conditions.
13. Resource policy evaluation.
14. EventBridge `PutEvents`.
15. EventBridge `PutRule`.
16. EventBridge `PutTargets`.
17. EventBridge `TestEventPattern`.
18. SQS `SetQueueAttributes`.
19. SQS `GetQueueAttributes`.
20. SQS `ReceiveMessage`.
21. EventBridge target DLQs.
22. CloudWatch invocation metrics.
23. EventId correlation.
24. Controlled fault injection.
25. AWS CLI troubleshooting.
26. Linux Bash.
27. jq JSON processing.
28. Root cause analysis.
29. Cloud Security Engineering.
30. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce application publishes order-created events to a custom EventBridge event bus.

An enabled EventBridge rule matches these events and sends them to an SQS queue.

An order-processing application consumes the messages to update order status, inventory, and downstream workflows.

### Expected Behavior

```text
Order Application
        |
        v
EventBridge Custom Bus
        |
        v
Enabled EventBridge Rule
        |
        v
Matching Order Event
        |
        v
SQS Resource Policy
        |
        v
SendMessage Authorized
        |
        v
Order Queue
        |
        v
Order Processing
```

### Incident Description

During a security policy update, the queue policy's `aws:SourceArn` condition is changed to reference an unrelated EventBridge rule.

The original rule remains enabled and its event pattern is correct.

However, the SQS queue policy no longer authorizes delivery from the intended rule.

### Incident Symptoms

- PutEvents succeeds.
- EventBridge returns an EventId.
- The rule remains ENABLED.
- The event pattern matches.
- The SQS queue exists.
- The target ARN is correct.
- The queue policy references the wrong rule ARN.
- The intended queue does not receive the fault event.
- EventBridge may report failed invocations.
- The diagnostic DLQ can preserve failed delivery information.

### Potential Business Impact

- Delayed order processing.
- Missing workflow notifications.
- Delayed inventory updates.
- Interrupted application integrations.
- Missing cloud security notifications.
- Increased operational troubleshooting time.

---

## 04. AWS Architecture

### Healthy Architecture

```text
                 Order Application
                        |
                        v
                   PutEvents
                        |
                        v
                 Custom Event Bus
                        |
                        v
                 Enabled Rule
                        |
                        v
                  Pattern Match
                        |
                        v
                 SQS Queue Policy
              Correct aws:SourceArn
                        |
                        v
                SendMessage Allowed
                        |
                        v
                  Main SQS Queue
                        |
                        v
                 ORD-6001 Received
```

### Faulty Architecture

```text
                 Order Application
                        |
                        v
                  EventBridge Bus
                        |
                        v
                   Enabled Rule
                        |
                        v
                   Pattern Match
                        |
                        v
                 SQS Queue Policy
              Incorrect aws:SourceArn
                        |
                        X
                SendMessage Denied
                        |
                        v
                 Invocation Failure
                        |
                        v
                 EventBridge DLQ
                        |
                        v
                 Error Diagnostics
```

### Recovery Architecture

```text
                EventBridge Rule
                       |
                       v
               Correct SQS Policy
                       |
                       v
              SendMessage Allowed
                       |
                       v
                  SQS Queue
                       |
                       v
                ORD-6003 Received
```

### Component Responsibilities

| Component | Responsibility |
|---|---|
| EventBridge Bus | Receives published events |
| EventBridge Rule | Matches events |
| Event Pattern | Determines routing conditions |
| Rule Target | Identifies SQS destination |
| Main SQS Queue | Stores successfully delivered events |
| SQS Policy | Authorizes EventBridge to send messages |
| Diagnostic DLQ | Preserves eligible failed deliveries |
| CloudWatch | Monitors rule and invocation activity |
| AWS STS | Confirms caller identity |
| AWS CLI | Creates and investigates resources |

---

## 05. Understanding EventBridge-to-SQS Integration

EventBridge-to-SQS delivery involves several distinct stages.

```text
Publish Event
      |
      v
EventBridge Accepts Event
      |
      v
Rule Evaluates Pattern
      |
      v
Event Matches
      |
      v
EventBridge Sends to SQS
      |
      v
SQS Evaluates Authorization
      |
      v
Message Accepted
```

A failure at one stage does not necessarily indicate a failure at another.

### Key Difference

`PutEvents` success confirms event publication acceptance.

It does not prove:

- Rule matching.
- Target invocation success.
- SQS authorization.
- Message receipt.
- Downstream processing.

Each component must be investigated independently.

---

## 06. Understanding SQS Resource-Based Policies

Amazon SQS supports resource-based policies that define which principals can perform actions on a queue.

For a classic EventBridge rule targeting SQS, the queue policy should authorize the EventBridge service principal.

### Required Policy Elements

```text
Effect: Allow

Principal: events.amazonaws.com

Action: sqs:SendMessage

Resource: SQS Queue ARN

Condition:
    aws:SourceArn = EventBridge Rule ARN
```

### Example

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowEventBridge",
      "Effect": "Allow",
      "Principal": {
        "Service": "events.amazonaws.com"
      },
      "Action": "sqs:SendMessage",
      "Resource": "arn:aws:sqs:us-east-1:123456789012:orders",
      "Condition": {
        "ArnEquals": {
          "aws:SourceArn": "arn:aws:events:us-east-1:123456789012:rule/orders-bus/orders-rule"
        }
      }
    }
  ]
}
```

The account number above is illustrative.

### Security Benefit

The SourceArn condition restricts delivery to the intended EventBridge rule rather than broadly allowing unrelated rules.

---

## 07. Understanding the SourceArn Failure

### Actual Rule ARN

```text
arn:aws:events:us-east-1:ACCOUNT_ID:rule/eb-lab06-order-bus/eb-lab06-order-rule
```

### Faulty Policy SourceArn

```text
arn:aws:events:us-east-1:ACCOUNT_ID:rule/eb-lab06-order-bus/eb-lab06-wrong-rule
```

### Evaluation

```text
Actual EventBridge Rule
          |
          v
eb-lab06-order-rule
          |
          v
Queue Policy SourceArn
          |
          v
eb-lab06-wrong-rule
          |
          X
Condition Does Not Match
          |
          v
No Applicable Allow
          |
          v
Authorization Failure
```

### Important

An incorrect `aws:SourceArn` condition can prevent delivery even when the correct AWS service principal and `sqs:SendMessage` action appear in the policy.

---

## 08. Understanding EventBridge Target DLQs

An EventBridge target dead-letter queue helps investigate events that EventBridge fails to deliver.

### DLQ Processing

```text
Matching Event
      |
      v
SQS Target Invocation
      |
   +--+--+
   |     |
Success Failure
   |     |
   v     v
Main   Retry / Failure Handling
Queue        |
             v
         EventBridge DLQ
             |
             v
       Failure Diagnostics
```

### Diagnostic Attributes

DLQ messages can contain:

- `ERROR_CODE`
- `ERROR_MESSAGE`
- `RULE_ARN`
- `TARGET_ARN`
- `RETRY_ATTEMPTS`
- `EXHAUSTED_RETRY_CONDITION`

### Important Difference

The EventBridge target DLQ is configured on the EventBridge rule target.

It is not an SQS redrive policy on the main queue.

### Reliability Lesson

A DLQ stores failed delivery evidence but does not automatically fix permissions or reprocess events.

---

## 09. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Bash.
- jq.
- AWS credentials with the necessary permissions.

### Relevant IAM Actions

```text
sts:GetCallerIdentity

events:CreateEventBus
events:DescribeEventBus
events:DeleteEventBus
events:PutRule
events:DescribeRule
events:PutTargets
events:ListTargetsByRule
events:RemoveTargets
events:DeleteRule
events:PutEvents
events:TestEventPattern
events:ListTagsForResource

sqs:CreateQueue
sqs:GetQueueUrl
sqs:GetQueueAttributes
sqs:SetQueueAttributes
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:ListQueueTags
sqs:DeleteQueue

cloudwatch:GetMetricStatistics
```

These are relevant API actions, not a complete IAM policy.

### Safety Rules

- Use dedicated Lab 06 resources.
- Verify your AWS account and Region.
- Never overwrite production queue policies.
- Use fabricated order events.
- Preserve the healthy queue policy.
- Keep generated account-specific files private.
- Verify recovery before cleanup.
- Delete unused resources.

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Directory

```bash
cd ~/aws-eventbridge-troubleshooting-labs

mkdir -p 06-eventbridge-to-sqs-failure

cd 06-eventbridge-to-sqs-failure

mkdir -p evidence
```

### Step 2 — Verify Tools

```bash
aws --version

jq --version

aws sts get-caller-identity
```

Install jq if needed:

```bash
sudo apt update
sudo apt install -y jq
```

### Step 3 — Configure Variables

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

export ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

export BUS_NAME="eb-lab06-order-bus"
export RULE_NAME="eb-lab06-order-rule"

export QUEUE_NAME="eb-lab06-order-queue"
export DLQ_NAME="eb-lab06-eventbridge-dlq"

export TARGET_ID="OrderQueueTarget"

export PROJECT_TAG="EventBridge-Troubleshooting-Lab06"

export BUS_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:event-bus/${BUS_NAME}"

export RULE_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:rule/${BUS_NAME}/${RULE_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"

export DLQ_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${DLQ_NAME}"

export WRONG_RULE_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:rule/${BUS_NAME}/eb-lab06-wrong-rule"
```

### Step 4 — Verify Variables

```bash
echo "$ACCOUNT_ID"
echo "$BUS_ARN"
echo "$RULE_ARN"
echo "$QUEUE_ARN"
echo "$DLQ_ARN"
echo "$WRONG_RULE_ARN"
```

### Step 5 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
evidence/

# Generated account-specific policies
sqs-policy-healthy.json
sqs-policy-faulty.json
dlq-policy.json
queue-attributes.json
dlq-attributes.json

# Local environment
lab06-resources.env
.env
.env.*

# Secrets and logs
*.log
*.pem
*.key
EOF
```

---

## 11. Check for Existing Resources

### Event Bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Main SQS Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

### Diagnostic DLQ

```bash
aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --region "$AWS_REGION"
```

### Expected Result

For a fresh lab, these commands should return resource-not-found responses.

If resources exist, verify ownership before continuing.

---

## 12. Create the Custom EventBridge Bus

### Step 1 — Create

```bash
aws events create-event-bus \
  --name "$BUS_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/bus-created.json
```

### Step 2 — Describe

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/bus-baseline.json
```

### Step 3 — Verify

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

The custom event bus is available for application events.

---

## 13. Create the Main SQS Queue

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

### Step 2 — Retrieve URL

```bash
export QUEUE_URL=$(aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 3 — Verify Queue ARN

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names QueueArn \
  --region "$AWS_REGION" \
  > evidence/queue-baseline.json
```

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

## 14. Create the Diagnostic SQS DLQ

### Step 1 — Create DLQ

```bash
aws sqs create-queue \
  --queue-name "$DLQ_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/dlq-created.json
```

### Step 2 — Retrieve DLQ URL

```bash
export DLQ_URL=$(aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 3 — Verify ARN

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names QueueArn \
  --region "$AWS_REGION" \
  > evidence/dlq-baseline.json
```

```bash
jq -e \
  --arg arn "$DLQ_ARN" \
  '.Attributes.QueueArn == $arn' \
  evidence/dlq-baseline.json
```

Expected:

```text
true
```

### Expected Outcome

Two SQS queues are ready:

- Main queue for successful EventBridge deliveries.
- Diagnostic DLQ for eligible failed target deliveries.

---

## 15. Create the EventBridge Rule

### Step 1 — Create `event-pattern.json`

```bash
cat > event-pattern.json <<'EOF'
{
  "source": ["com.lab06.orders"],
  "detail-type": ["OrderCreated"]
}
EOF
```

### Step 2 — Validate JSON

```bash
jq . event-pattern.json
```

### Step 3 — Create Rule

```bash
aws events put-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --event-pattern file://event-pattern.json \
  --state ENABLED \
  --description "Lab 06 order events to SQS" \
  --region "$AWS_REGION" \
  > evidence/rule-created.json
```

### Step 4 — Describe Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-baseline.json
```

### Step 5 — Verify Rule State

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-baseline.json
```

Expected:

```text
true
```

### Expected Outcome

An enabled EventBridge rule matches events from `com.lab06.orders` with detail type `OrderCreated`.

---

## 16. Configure the Healthy SQS Resource Policy

### Step 1 — Generate Healthy Queue Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowEventBridgeLab06",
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
  }' > sqs-policy-healthy.json
```

### Step 2 — Inspect Policy

```bash
jq . sqs-policy-healthy.json
```

### Step 3 — Generate Queue Attributes

```bash
jq -n \
  --arg policy "$(jq -c . sqs-policy-healthy.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json
```

### Step 4 — Apply Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 5 — Retrieve Active Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-baseline.json
```

### Step 6 — Validate Authorization

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-baseline.json |
jq -e \
  --arg queue "$QUEUE_ARN" \
  --arg rule "$RULE_ARN" '
  [
    .Statement[]
    | select(
        .Effect == "Allow"
        and .Principal.Service == "events.amazonaws.com"
        and .Action == "sqs:SendMessage"
        and .Resource == $queue
        and .Condition.ArnEquals["aws:SourceArn"] == $rule
      )
  ]
  | length == 1
'
```

Expected:

```text
true
```

### Security Finding

The main SQS queue authorizes the exact EventBridge rule ARN.

---

## 17. Configure the Diagnostic DLQ Policy

The diagnostic DLQ needs separate authorization.

Its policy must remain healthy during fault injection.

### Step 1 — Create Policy

```bash
jq -n \
  --arg dlq "$DLQ_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowEventBridgeLab06DLQ",
        Effect: "Allow",
        Principal: {
          Service: "events.amazonaws.com"
        },
        Action: "sqs:SendMessage",
        Resource: $dlq,
        Condition: {
          ArnEquals: {
            "aws:SourceArn": $rule
          }
        }
      }
    ]
  }' > dlq-policy.json
```

### Step 2 — Generate Attributes

```bash
jq -n \
  --arg policy "$(jq -c . dlq-policy.json)" \
  '{Policy:$policy}' \
  > dlq-attributes.json
```

### Step 3 — Apply Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attributes file://dlq-attributes.json \
  --region "$AWS_REGION"
```

### Step 4 — Retrieve Policy Evidence

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/dlq-policy-baseline.json
```

### Step 5 — Validate DLQ Authorization

```bash
jq -r '.Attributes.Policy' \
  evidence/dlq-policy-baseline.json |
jq -e \
  --arg dlq "$DLQ_ARN" \
  --arg rule "$RULE_ARN" '
  [
    .Statement[]
    | select(
        .Effect == "Allow"
        and .Principal.Service == "events.amazonaws.com"
        and .Action == "sqs:SendMessage"
        and .Resource == $dlq
        and .Condition.ArnEquals["aws:SourceArn"] == $rule
      )
  ]
  | length == 1
'
```

Expected:

```text
true
```

### Expected Outcome

The DLQ permits EventBridge to deliver failed-invocation diagnostic records.

---

## 18. Attach the Healthy SQS Target

### Step 1 — Generate `target.json`

```bash
jq -n \
  --arg id "$TARGET_ID" \
  --arg queue "$QUEUE_ARN" \
  --arg dlq "$DLQ_ARN" \
  '[{
    Id: $id,
    Arn: $queue,
    DeadLetterConfig: {
      Arn: $dlq
    },
    RetryPolicy: {
      MaximumRetryAttempts: 0,
      MaximumEventAgeInSeconds: 60
    }
  }]' > target.json
```

### Step 2 — Attach Target

```bash
aws events put-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --targets file://target.json \
  --region "$AWS_REGION" \
  > evidence/targets-created.json
```

### Step 3 — Verify Registration

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/targets-created.json
```

Expected:

```text
true
```

### Step 4 — Inspect Targets

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/targets-baseline.json
```

### Step 5 — Validate Target and DLQ

```bash
jq -e \
  --arg queue "$QUEUE_ARN" \
  --arg dlq "$DLQ_ARN" '
  [
    .Targets[]
    | select(
        .Id == "OrderQueueTarget"
        and .Arn == $queue
        and .DeadLetterConfig.Arn == $dlq
      )
  ]
  | length == 1
' evidence/targets-baseline.json
```

Expected:

```text
true
```

### Retry Configuration

The target uses:

```text
MaximumRetryAttempts = 0
MaximumEventAgeInSeconds = 60
```

This is a controlled lab configuration intended to simplify failure investigation.

For production workloads, configure retry policies based on delivery reliability requirements.

---

## 19. Establish Healthy Baseline — ORD-6001

### Step 1 — Create Baseline Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab06.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-6001",
      phase: "BASELINE",
      status: "CREATED"
    } | tojson),
    EventBusName: $bus
  }]' > baseline-event.json
```

### Step 2 — Publish Event

```bash
aws events put-events \
  --entries file://baseline-event.json \
  --region "$AWS_REGION" \
  > evidence/baseline-publish.json
```

### Step 3 — Verify Publication

```bash
jq -e '
  .FailedEntryCount == 0
  and .Entries[0].EventId != null
' evidence/baseline-publish.json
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
  > evidence/baseline-receive.json
```

Repeat this command if the message is not immediately available.

### Step 5 — Inspect Event Body

```bash
jq '.Messages[]?.Body | fromjson' \
  evidence/baseline-receive.json
```

### Step 6 — Verify ORD-6001

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .source == "com.lab06.orders"
        and .["detail-type"] == "OrderCreated"
        and .detail.order_id == "ORD-6001"
      )
  ]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

### Step 7 — Capture EventId

```bash
export BASELINE_EVENT_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/baseline-publish.json)
```

### Step 8 — Correlate EventId

```bash
jq -e \
  --arg id "$BASELINE_EVENT_ID" '
  [
    .Messages[]?
    | .Body | fromjson
    | select(.id == $id)
  ]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

### Step 9 — Delete Verified Message

```bash
export BASELINE_RECEIPT=$(jq -r \
  --arg id "$BASELINE_EVENT_ID" '
  .Messages[]?
  | select((.Body | fromjson | .id) == $id)
  | .ReceiptHandle
' evidence/baseline-receive.json)

test -n "$BASELINE_RECEIPT" || {
  echo "Baseline not verified. Do not inject fault."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$BASELINE_RECEIPT" \
  --region "$AWS_REGION"
```

### Step 10 — Inspect Diagnostic DLQ

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-attribute-names All \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/dlq-baseline-receive.json
```

Expected: no baseline failure message.

### Baseline Findings

| Component | Expected Result |
|---|---|
| Event Bus | Healthy |
| Rule | ENABLED |
| Pattern | Correct |
| Target ARN | Correct |
| Main Queue | Exists |
| Queue Policy | Correct |
| ORD-6001 | Delivered |
| EventId Correlation | Verified |
| DLQ | No baseline failure |

**Do not inject the fault until baseline delivery is verified.**

---

## 20. Fault Injection — Incorrect SourceArn

### Objective

Change only the main SQS queue policy.

Leave the following unchanged:

- EventBridge event bus.
- EventBridge rule.
- Event pattern.
- Target ARN.
- Main SQS queue.
- Diagnostic DLQ policy.

### Step 1 — Back Up Queue Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-before-fault.json
```

### Step 2 — Create Faulty Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg wrong "$WRONG_RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowWrongEventBridgeRule",
        Effect: "Allow",
        Principal: {
          Service: "events.amazonaws.com"
        },
        Action: "sqs:SendMessage",
        Resource: $queue,
        Condition: {
          ArnEquals: {
            "aws:SourceArn": $wrong
          }
        }
      }
    ]
  }' > sqs-policy-faulty.json
```

### Step 3 — Compare Healthy and Faulty Policies

```bash
diff -u \
  sqs-policy-healthy.json \
  sqs-policy-faulty.json
```

The important difference:

```text
Healthy:
aws:SourceArn = eb-lab06-order-rule

Faulty:
aws:SourceArn = eb-lab06-wrong-rule
```

### Step 4 — Generate Faulty Queue Attributes

```bash
jq -n \
  --arg policy "$(jq -c . sqs-policy-faulty.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json
```

### Step 5 — Apply Faulty Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 6 — Retrieve Active Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-after-fault.json
```

### Step 7 — Verify Incorrect SourceArn

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-after-fault.json |
jq -e \
  --arg wrong "$WRONG_RULE_ARN" '
  [
    .Statement[]
    | select(
        .Condition.ArnEquals["aws:SourceArn"] == $wrong
      )
  ]
  | length == 1
'
```

Expected:

```text
true
```

### Step 8 — Verify the Correct Rule Is Missing

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-after-fault.json |
jq -e \
  --arg rule "$RULE_ARN" '
  [
    .Statement[]
    | select(
        .Effect == "Allow"
        and .Principal.Service == "events.amazonaws.com"
        and .Action == "sqs:SendMessage"
        and .Condition.ArnEquals["aws:SourceArn"] == $rule
      )
  ]
  | length == 0
'
```

Expected:

```text
true
```

This checks the lab's resource policy, not every possible authorization path in an AWS account.

### Fault Result

```text
EventBridge Rule
       |
       v
SQS Queue Policy
       |
       v
Incorrect SourceArn
       |
       X
No Matching Allow
       |
       v
SendMessage Denied
```

Allow SQS policy updates to propagate before conducting the fault test.

---

## 21. Reproduce the Failure — ORD-6002

### Step 1 — Create Fault Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab06.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-6002",
      phase: "FAULT",
      status: "CREATED"
    } | tojson),
    EventBusName: $bus
  }]' > fault-event.json
```

### Step 2 — Record Fault Start

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > evidence/fault-start.txt
```

### Step 3 — Publish Event

```bash
aws events put-events \
  --entries file://fault-event.json \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json
```

### Step 4 — Verify PutEvents

```bash
jq -e '
  .FailedEntryCount == 0
  and .Entries[0].EventId != null
' evidence/fault-publish.json
```

Expected:

```text
true
```

### Step 5 — Save EventId

```bash
export FAULT_EVENT_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/fault-publish.json)

echo "$FAULT_EVENT_ID"
```

### Step 6 — Poll Main Queue

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-main-queue-receive.json
```

### Step 7 — Inspect Response

```bash
jq . evidence/fault-main-queue-receive.json
```

A possible response:

```json
{}
```

### Step 8 — Verify ORD-6002 Not Observed

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson?
    | select(.detail.order_id == "ORD-6002")
  ]
  | length == 0
' evidence/fault-main-queue-receive.json
```

Expected after the faulty policy takes effect:

```text
true
```

### Fault Findings

| Component | Expected |
|---|---|
| PutEvents | Successful |
| Rule | ENABLED |
| Pattern | Correct |
| Target ARN | Correct |
| Queue | Exists |
| Queue Policy | Incorrect |
| ORD-6002 | Not observed |
| Expected Failure | Authorization denied |

**A single empty receive operation is supporting evidence, not conclusive proof of delivery failure.**

---

## 22. Investigate the Diagnostic DLQ

### Step 1 — Receive DLQ Messages

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-attribute-names All \
  --message-system-attribute-names All \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-dlq-receive.json
```

Repeat if no record appears immediately.

### Step 2 — Inspect Complete Messages

```bash
jq '.Messages[]?' \
  evidence/fault-dlq-receive.json
```

### Step 3 — Extract Diagnostics

```bash
jq '
  .Messages[]?
  | {
      error_code:
        .MessageAttributes.ERROR_CODE.StringValue,
      error_message:
        .MessageAttributes.ERROR_MESSAGE.StringValue,
      rule_arn:
        .MessageAttributes.RULE_ARN.StringValue,
      target_arn:
        .MessageAttributes.TARGET_ARN.StringValue,
      retry_attempts:
        .MessageAttributes.RETRY_ATTEMPTS.StringValue,
      exhausted_retry_condition:
        .MessageAttributes.EXHAUSTED_RETRY_CONDITION.StringValue
    }
' evidence/fault-dlq-receive.json
```

### Step 4 — Inspect Error Code

```bash
jq -r '
  .Messages[]?
  | .MessageAttributes.ERROR_CODE.StringValue
' evidence/fault-dlq-receive.json
```

The error can indicate missing permissions, such as `NO_PERMISSIONS`.

Do not assume an exact error code before inspecting the actual AWS response.

### Step 5 — Inspect Error Message

```bash
jq -r '
  .Messages[]?
  | .MessageAttributes.ERROR_MESSAGE.StringValue
' evidence/fault-dlq-receive.json
```

Look for evidence of denied SQS delivery or insufficient target authorization.

### Step 6 — Correlate the Original Event

```bash
jq -e \
  --arg id "$FAULT_EVENT_ID" '
  [
    .Messages[]?
    | .Body | fromjson?
    | select(.id == $id)
  ]
  | length > 0
' evidence/fault-dlq-receive.json
```

Expected if the event reached the DLQ:

```text
true
```

### Step 7 — Verify Target ARN

```bash
jq -e \
  --arg arn "$QUEUE_ARN" '
  [
    .Messages[]?
    | select(
        .MessageAttributes.TARGET_ARN.StringValue == $arn
      )
  ]
  | length > 0
' evidence/fault-dlq-receive.json
```

Expected:

```text
true
```

### Investigation Evidence

| Evidence File | Purpose |
|---|---|
| fault-publish.json | Confirms publication |
| queue-policy-after-fault.json | Captures incorrect SourceArn |
| fault-main-queue-receive.json | Main queue observation |
| fault-dlq-receive.json | Diagnostic failure record |
| fault-start.txt | Incident timestamp |

### Important

Do not delete the DLQ message before preserving or processing its contents.

---

## 23. Investigate the Active AWS Configuration

### Step 1 — Describe EventBridge Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-investigation.json
```

```bash
jq '{
  Name,
  Arn,
  State,
  EventPattern
}' evidence/rule-investigation.json
```

Verify:

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-investigation.json
```

### Step 2 — Verify the SQS Target

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/target-investigation.json
```

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [
    .Targets[]
    | select(.Arn == $queue)
  ]
  | length == 1
' evidence/target-investigation.json
```

Expected:

```text
true
```

### Step 3 — Create a Complete Test Event

```bash
jq -n \
  --arg account "$ACCOUNT_ID" \
  --arg region "$AWS_REGION" \
  '{
    version: "0",
    id: "11111111-2222-3333-4444-555555555555",
    source: "com.lab06.orders",
    "detail-type": "OrderCreated",
    account: $account,
    time: "2026-12-04T15:00:00Z",
    region: $region,
    resources: [],
    detail: {
      order_id: "ORD-6002",
      phase: "FAULT",
      status: "CREATED"
    }
  }' > test-event.json
```

The fixed timestamp is illustrative.

### Step 4 — Test Event Pattern

```bash
aws events test-event-pattern \
  --event-pattern file://event-pattern.json \
  --event file://test-event.json \
  --region "$AWS_REGION" \
  > evidence/pattern-test.json
```

```bash
jq -e '.Result == true' \
  evidence/pattern-test.json
```

Expected:

```text
true
```

### Step 5 — Retrieve Queue Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-investigation.json
```

### Step 6 — Extract Configured SourceArn

```bash
export CONFIGURED_SOURCE_ARN=$(jq -r \
  '.Attributes.Policy' \
  evidence/queue-policy-investigation.json |
jq -r '
  .Statement[]
  | select(.Sid == "AllowWrongEventBridgeRule")
  | .Condition.ArnEquals["aws:SourceArn"]
')
```

### Step 7 — Compare ARNs

```bash
echo "Actual rule: $RULE_ARN"

echo "Policy rule: $CONFIGURED_SOURCE_ARN"

if [[ "$CONFIGURED_SOURCE_ARN" != "$RULE_ARN" ]]; then
  echo "ROOT CAUSE FOUND"
  echo "Incorrect SQS policy SourceArn."
fi
```

Expected:

```text
ROOT CAUSE FOUND
Incorrect SQS policy SourceArn.
```

### Investigation Summary

| Check | Finding |
|---|---|
| Event bus | Healthy |
| Rule | ENABLED |
| Pattern | Matches |
| Target ARN | Correct |
| Queue | Exists |
| EventBridge principal | Correct |
| SendMessage action | Present |
| SourceArn | Incorrect |
| Root cause | SQS resource-policy mismatch |

---

## 24. CloudWatch Metrics Investigation

EventBridge publishes rule-activity metrics to CloudWatch.

### Relevant Metrics

| Metric | Meaning |
|---|---|
| TriggeredRules | Rule trigger activity |
| Invocations | Target invocation activity |
| FailedInvocations | Failed target invocations |
| InvocationsSentToDlq | Failed events delivered to DLQ |
| InvocationsFailedToBeSentToDlq | Failed DLQ transfers |

### Step 1 — Configure Time Window

```bash
export START_TIME=$(date -u -d '60 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 2 — Retrieve Metrics

```bash
for METRIC in \
  TriggeredRules \
  Invocations \
  FailedInvocations \
  InvocationsSentToDlq \
  InvocationsFailedToBeSentToDlq
do
  aws cloudwatch get-metric-statistics \
    --namespace AWS/Events \
    --metric-name "$METRIC" \
    --dimensions \
      Name=EventBusName,Value="$BUS_NAME" \
      Name=RuleName,Value="$RULE_NAME" \
    --start-time "$START_TIME" \
    --end-time "$END_TIME" \
    --period 60 \
    --statistics Sum \
    --region "$AWS_REGION" \
    > "evidence/metric-${METRIC}.json"
done
```

### Step 3 — Inspect Metrics

```bash
for METRIC in \
  TriggeredRules \
  Invocations \
  FailedInvocations \
  InvocationsSentToDlq \
  InvocationsFailedToBeSentToDlq
do
  echo "=== $METRIC ==="
  jq '.Datapoints' "evidence/metric-${METRIC}.json"
done
```

### Expected Interpretation

The rule continues to match valid events.

The destination authorization fails because its queue policy references the wrong rule ARN.

CloudWatch may report target invocation failures and DLQ deliveries.

### Monitoring Limitations

- Metrics may be delayed.
- Baseline and recovery traffic may appear in the same time window.
- Empty datapoints do not automatically prove a healthy or unhealthy system.
- Newly created custom buses can have additional monitoring options in `AWS/EventsV2`.

Use actual policy evidence and DLQ records alongside CloudWatch.

---

## 25. Root Cause Analysis — Five Whys

### Primary Root Cause

The SQS queue resource-based policy references the wrong EventBridge rule ARN in its `aws:SourceArn` condition.

### Five Whys

**Why 1 — Why wasn't ORD-6002 delivered?**

EventBridge could not successfully send the event to SQS.

**Why 2 — Why was the SendMessage operation unauthorized?**

The SQS queue policy did not contain an applicable Allow statement for the actual EventBridge rule.

**Why 3 — Why didn't the policy match the rule?**

Its SourceArn referenced `eb-lab06-wrong-rule`.

**Why 4 — Why did event publication still succeed?**

EventBridge publishing and target authorization are separate operations.

**Why 5 — How could the incident be prevented?**

Use infrastructure as code, validate rule ARNs in SQS policies, review changes, and perform end-to-end integration tests.

### Root Cause Diagram

```text
SQS Queue Policy Modified
             |
             v
Incorrect SourceArn
             |
             v
EventBridge Rule Matches
             |
             v
SendMessage Attempt
             |
             X
No Matching Policy Allow
             |
             v
Target Authorization Failure
             |
             v
DLQ Diagnostics
```

### Root Cause Classification

| Category | Finding |
|---|---|
| Primary service | EventBridge |
| Destination | Amazon SQS |
| Failure type | Authorization |
| Faulty resource | SQS queue policy |
| Incorrect field | aws:SourceArn |
| Correct action | sqs:SendMessage |
| Correct principal | events.amazonaws.com |
| Remediation | Restore exact rule ARN |

---

## 26. Remediation — Restore Healthy SQS Policy

### Step 1 — Generate Correct Queue Attributes

```bash
jq -n \
  --arg policy "$(jq -c . sqs-policy-healthy.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json
```

### Step 2 — Restore Healthy Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Restored Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-restored.json
```

### Step 4 — Validate Permission

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-restored.json |
jq -e \
  --arg queue "$QUEUE_ARN" \
  --arg rule "$RULE_ARN" '
  [
    .Statement[]
    | select(
        .Effect == "Allow"
        and .Principal.Service == "events.amazonaws.com"
        and .Action == "sqs:SendMessage"
        and .Resource == $queue
        and .Condition.ArnEquals["aws:SourceArn"] == $rule
      )
  ]
  | length == 1
'
```

Expected:

```text
true
```

### Remediation Result

```text
EventBridge Rule
       |
       v
Correct SourceArn
       |
       v
SQS Resource Policy Allows SendMessage
       |
       v
SQS Target Can Receive Events
```

Allow the queue-policy update to propagate before verifying recovery.

---

## 27. Recovery Verification — ORD-6003

### Step 1 — Create Recovery Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab06.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-6003",
      phase: "RECOVERY",
      status: "CREATED"
    } | tojson),
    EventBusName: $bus
  }]' > recovery-event.json
```

### Step 2 — Publish

```bash
aws events put-events \
  --entries file://recovery-event.json \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 3 — Verify Publication

```bash
jq -e '
  .FailedEntryCount == 0
  and .Entries[0].EventId != null
' evidence/recovery-publish.json
```

Expected:

```text
true
```

### Step 4 — Receive from Main Queue

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/recovery-receive.json
```

Repeat if the event is not available immediately.

### Step 5 — Verify ORD-6003

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .detail.order_id == "ORD-6003"
        and .detail.phase == "RECOVERY"
      )
  ]
  | length > 0
' evidence/recovery-receive.json
```

Expected:

```text
true
```

### Step 6 — Capture Recovery EventId

```bash
export RECOVERY_EVENT_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/recovery-publish.json)
```

### Step 7 — Correlate EventId

```bash
jq -e \
  --arg id "$RECOVERY_EVENT_ID" '
  [
    .Messages[]?
    | .Body | fromjson
    | select(.id == $id)
  ]
  | length > 0
' evidence/recovery-receive.json
```

Expected:

```text
true
```

### Step 8 — Delete Verified Recovery Message

```bash
export RECOVERY_RECEIPT=$(jq -r \
  --arg id "$RECOVERY_EVENT_ID" '
  .Messages[]?
  | select((.Body | fromjson | .id) == $id)
  | .ReceiptHandle
' evidence/recovery-receive.json)

test -n "$RECOVERY_RECEIPT" || {
  echo "Recovery event not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$RECOVERY_RECEIPT" \
  --region "$AWS_REGION"
```

### Before-and-After Comparison

| Check | Baseline | Fault | Recovery |
|---|---|---|---|
| Event Bus | Healthy | Healthy | Healthy |
| Rule | ENABLED | ENABLED | ENABLED |
| Pattern | Correct | Correct | Correct |
| Target ARN | Correct | Correct | Correct |
| SQS Policy | Correct | Wrong SourceArn | Restored |
| Event | ORD-6001 | ORD-6002 | ORD-6003 |
| PutEvents | Successful | Successful | Successful |
| Main Queue Delivery | Verified | Not observed | Verified |
| DLQ | No failure expected | Failure diagnostics | No new failure expected |

### Recovery Consideration

Fixing the queue policy does not automatically replay events already sent to the EventBridge DLQ.

Recover failed business events through a separate controlled process when necessary.

---

## 28. Cloud Security, Cost, and Cleanup

### Cloud Security Engineering Considerations

**Least privilege:** Restrict SQS SendMessage permissions to the intended EventBridge rule.

**SourceArn validation:** Ensure queue policies reference the correct event bus and rule.

**Service principal:** Use `events.amazonaws.com` for classic EventBridge rule delivery.

**Change management:** Review SQS queue policy changes before applying them.

**Monitoring:** Monitor failed invocations and diagnostic DLQ activity.

**KMS encryption:** If the queue uses a customer-managed KMS key, configure the required key permissions.

**Reliable processing:** Use DLQs and documented failed-event recovery procedures.

**Idempotency:** Ensure downstream consumers can safely process duplicate or replayed events.

**Auditability:** Review relevant EventBridge and SQS configuration changes using CloudTrail.

### Cost Management

| Resource | Potential Charge |
|---|---|
| EventBridge custom event bus | Custom event ingestion |
| Main SQS queue | API requests |
| Diagnostic DLQ | Requests and storage |
| CloudWatch | Applicable metrics and monitoring |

Avoid unnecessary event publishing and clean up disposable resources.

### Save Environment Variables

```bash
cat > lab06-resources.env <<EOF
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
export DLQ_NAME="$DLQ_NAME"
export DLQ_ARN="$DLQ_ARN"
export DLQ_URL="$DLQ_URL"
export TARGET_ID="$TARGET_ID"
export WRONG_RULE_ARN="$WRONG_RULE_ARN"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab06-resources.env
```

Restore variables later:

```bash
source lab06-resources.env
```

### Preserve Final DLQ Evidence

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-attribute-names All \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/dlq-final-receive.json
```

Inspect:

```bash
jq '.Messages[]?' evidence/dlq-final-receive.json
```

Retrieve the fault event's receipt handle:

```bash
export DLQ_RECEIPT=$(jq -r \
  --arg id "$FAULT_EVENT_ID" '
  .Messages[]?
  | select((.Body | fromjson? | .id) == $id)
  | .ReceiptHandle
' evidence/dlq-final-receive.json)
```

Delete it only if evidence has been preserved and event recovery is unnecessary:

```bash
if [[ -n "$DLQ_RECEIPT" ]]; then
  aws sqs delete-message \
    --queue-url "$DLQ_URL" \
    --receipt-handle "$DLQ_RECEIPT" \
    --region "$AWS_REGION"
fi
```

### Cleanup Step 1 — Verify Resource Ownership

```bash
aws events list-tags-for-resource \
  --resource-arn "$BUS_ARN" \
  --region "$AWS_REGION"
```

```bash
aws sqs list-queue-tags \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

```bash
aws sqs list-queue-tags \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

Confirm the `Project` tag equals `EventBridge-Troubleshooting-Lab06`.

### Cleanup Step 2 — Save Final Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/final-queue-policy.json
```

### Cleanup Step 3 — Remove EventBridge Target

```bash
aws events remove-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --ids "$TARGET_ID" \
  --region "$AWS_REGION" \
  > evidence/targets-removed.json

jq -e '.FailedEntryCount == 0' \
  evidence/targets-removed.json
```

### Cleanup Step 4 — Delete Rule

```bash
aws events delete-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Cleanup Step 5 — Delete Event Bus

```bash
aws events delete-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Cleanup Step 6 — Delete Main Queue

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Cleanup Step 7 — Delete DLQ

```bash
aws sqs delete-queue \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

### Cleanup Step 8 — Verify Deletion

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

```bash
aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --region "$AWS_REGION"
```

Expected: resource-not-found responses after the deletion requests are processed.

### Cleanup Summary

| Resource | Expected State |
|---|---|
| EventBridge bus | Deleted |
| EventBridge rule | Deleted |
| SQS target | Removed |
| Main SQS queue | Deleted |
| Diagnostic DLQ | Deleted |
| SQS resource policies | Deleted with queues |
| IAM roles | None created |
| Local evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-EB-006 |
| Primary service | EventBridge |
| Destination | Amazon SQS |
| Failure type | Resource-based authorization |
| Faulty field | aws:SourceArn |
| Wrong rule | eb-lab06-wrong-rule |
| Correct rule | eb-lab06-order-rule |
| Baseline event | ORD-6001 |
| Fault event | ORD-6002 |
| Recovery event | ORD-6003 |
| Root cause | Incorrect queue policy |
| Remediation | Restore correct SourceArn |
| Verification | SQS receipt |
| Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured AWS CLI and Bash |
| Event Bus | Created custom bus |
| SQS | Created primary queue |
| DLQ | Created diagnostic queue |
| Rule | Created enabled rule |
| Authorization | Applied healthy queue policies |
| Target | Attached main queue |
| Baseline | Delivered ORD-6001 |
| Fault Injection | Changed SourceArn |
| Failure | ORD-6002 not delivered |
| Investigation | Examined policy and target |
| Monitoring | Reviewed CloudWatch and DLQ |
| Root Cause | Wrong SourceArn |
| Remediation | Restored healthy policy |
| Recovery | Delivered ORD-6003 |
| Cleanup | Deleted temporary resources |

This timeline describes the simulated procedure, not measured production incident timestamps.

### Interview Questions and Answers

**Q1. Why can EventBridge accept an event but fail to deliver it to SQS?**

Publishing, rule matching, and target authorization are separate stages.

**Q2. What is an SQS resource-based policy?**

A policy attached to a queue that controls access to the resource.

**Q3. What principal does EventBridge use for classic SQS rule targets?**

`events.amazonaws.com`.

**Q4. What permission is required?**

`sqs:SendMessage`.

**Q5. What does SourceArn do?**

It restricts the permission to requests associated with the specified EventBridge rule.

**Q6. What happens when the SourceArn references the wrong rule?**

The intended rule may no longer satisfy the policy's authorization condition.

**Q7. How do you inspect an SQS queue policy?**

Use `aws sqs get-queue-attributes --attribute-names Policy`.

**Q8. How do you update an SQS queue policy?**

Use `aws sqs set-queue-attributes`.

**Q9. Why should you inspect the event pattern separately?**

An incorrect pattern can prevent routing even when queue permissions are correct.

**Q10. What is TestEventPattern?**

An EventBridge API that evaluates whether a sample event matches a pattern.

**Q11. Why might FailedInvocations increase?**

EventBridge attempted to invoke a target and delivery failed.

**Q12. What is an EventBridge target DLQ?**

An SQS queue that stores eligible events EventBridge could not deliver.

**Q13. Why does the DLQ need its own policy?**

EventBridge requires permission to send diagnostic messages to that queue.

**Q14. Does fixing a resource policy replay failed events automatically?**

No.

**Q15. How can KMS affect EventBridge-to-SQS delivery?**

Customer-managed KMS keys may require additional permissions.

**Q16. Why is a correct target ARN insufficient?**

The destination may still deny the request through its resource-based policy.

**Q17. What is the difference between a target invocation failure and an event-pattern mismatch?**

A pattern mismatch prevents an event from being selected. A target invocation failure occurs after matching.

**Q18. How can you prevent queue-policy configuration drift?**

Use Terraform or CloudFormation, change reviews, and automated validation.

**Q19. Why is end-to-end testing important?**

It confirms that events actually reach the destination instead of merely being accepted by the event bus.

**Q20. How would you describe this incident in an interview?**

I created a custom EventBridge bus, an enabled rule, and an SQS queue with a least-privilege resource-based policy. I also configured a diagnostic DLQ for failed deliveries.

After verifying the healthy baseline, I deliberately changed the queue policy's SourceArn to reference a different EventBridge rule.

The event bus continued accepting events and the rule remained enabled, but SQS delivery was no longer authorized.

I investigated the active queue policy, target configuration, event pattern, CloudWatch metrics, and DLQ error metadata.

I identified the incorrect SourceArn as the root cause, restored the correct queue resource policy, and verified successful delivery of a new event.

This demonstrates AWS messaging, resource-policy troubleshooting, fault isolation, cloud security engineering, and production remediation.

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
│   ├── README.md
│   ├── .gitignore
│   ├── event-pattern.json
│   ├── target.json
│   ├── test-event.json
│   ├── baseline-event.json
│   ├── fault-event.json
│   ├── recovery-event.json
│   ├── sqs-policy-healthy.json
│   ├── sqs-policy-faulty.json
│   ├── dlq-policy.json
│   ├── queue-attributes.json
│   ├── dlq-attributes.json
│   ├── lab06-resources.env
│   │
│   └── evidence/
│       ├── bus-created.json
│       ├── bus-baseline.json
│       ├── queue-created.json
│       ├── queue-baseline.json
│       ├── dlq-created.json
│       ├── dlq-baseline.json
│       ├── rule-created.json
│       ├── rule-baseline.json
│       ├── queue-policy-baseline.json
│       ├── dlq-policy-baseline.json
│       ├── targets-created.json
│       ├── targets-baseline.json
│       ├── baseline-publish.json
│       ├── baseline-receive.json
│       ├── dlq-baseline-receive.json
│       ├── queue-policy-before-fault.json
│       ├── queue-policy-after-fault.json
│       ├── fault-start.txt
│       ├── fault-publish.json
│       ├── fault-main-queue-receive.json
│       ├── fault-dlq-receive.json
│       ├── rule-investigation.json
│       ├── target-investigation.json
│       ├── pattern-test.json
│       ├── queue-policy-investigation.json
│       ├── metric-TriggeredRules.json
│       ├── metric-Invocations.json
│       ├── metric-FailedInvocations.json
│       ├── metric-InvocationsSentToDlq.json
│       ├── metric-InvocationsFailedToBeSentToDlq.json
│       ├── queue-policy-restored.json
│       ├── recovery-publish.json
│       ├── recovery-receive.json
│       ├── dlq-final-receive.json
│       ├── final-queue-policy.json
│       └── targets-removed.json
│
├── 07-dead-letter-queue-configuration/
├── 08-event-archive-and-replay-troubleshooting/
├── 09-eventbridge-cross-account-event-failure/
└── 10-eventbridge-pipes-processing-failure/
```

### Recommended Public GitHub Structure

```text
06-eventbridge-to-sqs-failure/
├── README.md
├── .gitignore
├── event-pattern.json
├── target.json
├── test-event.json
├── baseline-event.json
├── fault-event.json
└── recovery-event.json
```

The account-specific queue policies, private evidence, and local environment variables are excluded from Git by default.

The complete instructions for recreating these files are included in this README.

### Skills Demonstrated

- Amazon EventBridge.
- Custom event buses.
- EventBridge rules.
- Event pattern matching.
- SQS target integration.
- Amazon SQS resource-based policies.
- `events.amazonaws.com`.
- `sqs:SendMessage`.
- `aws:SourceArn`.
- IAM condition evaluation.
- EventBridge dead-letter queues.
- EventId correlation.
- CloudWatch monitoring.
- AWS CLI v2.
- WSL2 Ubuntu.
- Bash scripting.
- jq JSON processing.
- Controlled fault injection.
- Root cause analysis.
- Least-privilege remediation.
- Cloud Security Engineering.
- AWS resource cleanup.

### Lessons Learned

This lab demonstrates how a correctly configured EventBridge rule can fail to deliver events because of an incorrect SQS resource-based policy.

We created a custom EventBridge bus, an enabled rule, a main SQS queue, and a diagnostic DLQ.

We verified healthy delivery by publishing ORD-6001 and receiving it from SQS.

Next, we deliberately changed the SQS policy's SourceArn to reference a different rule.

The EventBridge rule remained enabled, and the event pattern continued matching.

However, the queue policy no longer authorized delivery from the intended rule.

We investigated the queue policy, target configuration, event matching, DLQ diagnostics, and CloudWatch metrics.

The root cause was the incorrect SourceArn.

We restored the correct resource policy and verified successful delivery of ORD-6003.

Finally, we reviewed cloud security controls, monitoring, costs, and cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-EB-006 |
| Scenario | EventBridge to SQS Failure |
| Event Bus | eb-lab06-order-bus |
| Rule | eb-lab06-order-rule |
| Main Queue | eb-lab06-order-queue |
| Diagnostic DLQ | eb-lab06-eventbridge-dlq |
| Baseline | ORD-6001 delivered |
| Fault Injection | Incorrect SourceArn |
| Fault Event | ORD-6002 |
| Fault Observation | Main queue does not receive event |
| Root Cause | Incorrect SQS resource policy |
| Remediation | Restore correct SourceArn |
| Recovery | ORD-6003 delivered |
| Verification | SQS receipt and EventId |
| Security Review | Covered |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon EventBridge and Amazon SQS are commonly integrated in production event-driven architectures.

However, successful event publication and rule matching do not guarantee target delivery.

SQS resource-based policies must explicitly authorize the appropriate EventBridge service principal and rule ARN.

This lab demonstrates how to reproduce a queue-policy authorization failure, isolate it using AWS CLI and DLQ diagnostics, restore least-privilege permissions, and verify successful recovery.

**Key Takeaway:** When EventBridge events match a rule but fail to reach SQS, investigate the target queue's resource-based policy, especially `sqs:SendMessage`, `events.amazonaws.com`, and `aws:SourceArn`.

---

## Official AWS Documentation

- [Amazon EventBridge User Guide](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-what-is.html)
- [EventBridge Resource-Based Policies](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-use-resource-based.html)
- [EventBridge Targets](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-targets.html)
- [EventBridge Dead-Letter Queues](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-rule-dlq.html)
- [EventBridge Monitoring](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-monitoring.html)
- [Troubleshooting EventBridge Rules](https://repost.aws/knowledge-center/eventbridge-rules-troubleshoot)
- [AWS CLI — SetQueueAttributes](https://docs.aws.amazon.com/cli/latest/reference/sqs/set-queue-attributes.html)
- [AWS CLI — GetQueueAttributes](https://docs.aws.amazon.com/cli/latest/reference/sqs/get-queue-attributes.html)
- [AWS CLI — PutTargets](https://docs.aws.amazon.com/cli/latest/reference/events/put-targets.html)
- [AWS CLI — PutEvents](https://docs.aws.amazon.com/cli/latest/reference/events/put-events.html)
- [EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)