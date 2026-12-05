# Lab 07 — Amazon EventBridge Dead-Letter Queue Configuration Failure

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to troubleshoot an Amazon EventBridge dead-letter queue (DLQ) configuration failure caused by an incorrect Amazon SQS resource-based policy.

Amazon EventBridge is a serverless event-routing service used to connect applications, AWS services, and automated workflows.

When an EventBridge rule matches an incoming event, EventBridge attempts to deliver that event to its configured target.

However, target invocation can fail because of missing permissions, unavailable resources, throttling, or other service errors.

To protect against undeliverable events, EventBridge supports target dead-letter queues.

A DLQ can preserve failed event deliveries for troubleshooting and recovery.

However, the DLQ itself can also fail.

Common EventBridge DLQ configuration problems include:

- Missing SQS resource-based permissions.
- Incorrect `aws:SourceArn` conditions.
- Incorrect AWS service principals.
- Missing `sqs:SendMessage` permissions.
- Incorrect DLQ ARNs.
- Deleted DLQ resources.
- Unsupported queue configurations.
- AWS KMS authorization failures.
- Incorrect EventBridge target configurations.

In this lab, we create a custom EventBridge event bus, an enabled rule, a primary SQS target, and a diagnostic SQS DLQ.

We first verify normal event delivery.

Next, we deliberately break the primary target queue's resource-based policy while keeping the DLQ healthy.

We confirm that a failed event is preserved in the diagnostic DLQ.

Then, we deliberately modify the DLQ resource policy so that EventBridge can no longer send failed events to it.

We investigate the resulting failure using AWS CLI, SQS resource policies, EventBridge configuration, and CloudWatch metrics.

Finally, we restore the DLQ permission, verify successful failed-event preservation, repair the primary destination, and verify complete recovery.

**Primary Learning Outcome:** Understand why configuring a DLQ is insufficient unless it can successfully receive failed events, and learn how to investigate failures in both the primary target and its recovery mechanism.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-EB-007 |
| Lab Name | Dead-Letter Queue Configuration Failure |
| Difficulty | Intermediate–Advanced |
| Primary AWS Service | Amazon EventBridge |
| Target Service | Amazon SQS |
| Diagnostic Service | Amazon SQS DLQ |
| Monitoring | Amazon CloudWatch |
| Security | AWS IAM Resource-Based Policies |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| Event Bus | `eb-lab07-order-bus` |
| EventBridge Rule | `eb-lab07-order-rule` |
| Main Queue | `eb-lab07-order-queue` |
| Diagnostic DLQ | `eb-lab07-target-dlq` |
| Target ID | `OrderQueueTarget` |
| Event Source | `com.lab07.orders` |
| Detail Type | `OrderCreated` |
| Fault Injection | Incorrect DLQ `aws:SourceArn` |
| Primary Root Cause | Missing applicable DLQ authorization |
| Remediation | Restore correct DLQ resource policy |
| Project Tag | `EventBridge-Troubleshooting-Lab07` |

### Event Phases

| Event | Description |
|---|---|
| ORD-7001 | Healthy baseline |
| ORD-7002 | Primary target failure; DLQ healthy |
| ORD-7003 | Primary target and DLQ both fail |
| ORD-7004 | DLQ permission restored |
| ORD-7005 | Full end-to-end recovery |

### Incident Classification

**Category:** Event-Driven Reliability Failure

**Failure Type:** Secondary Failure-Handling System Failure

**Affected Component:** EventBridge Target DLQ

**Business Impact:** Failed events may not be preserved through the configured recovery mechanism.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. EventBridge custom event buses.
2. EventBridge rules.
3. Event patterns.
4. EventBridge targets.
5. Amazon SQS integration.
6. EventBridge target dead-letter queues.
7. SQS Standard queues.
8. EventBridge retry policies.
9. SQS resource-based policies.
10. AWS service principals.
11. `events.amazonaws.com`.
12. `sqs:SendMessage`.
13. `aws:SourceArn`.
14. `ArnEquals`.
15. EventBridge `PutEvents`.
16. EventBridge `PutTargets`.
17. EventBridge `DeadLetterConfig`.
18. SQS `SetQueueAttributes`.
19. SQS `GetQueueAttributes`.
20. SQS `ReceiveMessage`.
21. EventId correlation.
22. DLQ message attributes.
23. `FailedInvocations`.
24. `InvocationsSentToDlq`.
25. `InvocationsFailedToBeSentToDlq`.
26. Controlled fault injection.
27. Root cause analysis.
28. Production monitoring.
29. Cloud Security Engineering.
30. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce application publishes order-created events to a custom Amazon EventBridge event bus.

An enabled EventBridge rule forwards matching events to an Amazon SQS queue.

A downstream application consumes the queue messages and performs order processing.

The EventBridge target also has a diagnostic dead-letter queue.

### Normal Operation

```text
Order Application
        |
        v
EventBridge Event Bus
        |
        v
Enabled Rule
        |
        v
Primary SQS Target
        |
        v
Order Processing
```

If target delivery fails:

```text
Primary Target Failure
        |
        v
EventBridge Failure Handling
        |
        v
Diagnostic DLQ
        |
        v
Failed Event Preserved
```

### Production Incident

An infrastructure deployment accidentally modifies the diagnostic DLQ's queue policy.

The modified policy references an incorrect EventBridge rule ARN.

When the primary target encounters a delivery failure, EventBridge attempts to send the event to the DLQ.

However, the DLQ rejects the request because its resource-based policy does not authorize the actual rule.

### Incident Symptoms

- EventBridge accepts events.
- The rule remains enabled.
- The event pattern matches.
- The primary target fails.
- The DLQ exists.
- The DLQ ARN is correct.
- The DLQ resource policy references the wrong rule.
- Failed events are not observed in the DLQ.
- DLQ transfer failure metrics may increase.

### Business Impact

- Failed business events may not be recoverable from the DLQ.
- Security notifications may not reach their destinations.
- Incident investigation becomes more difficult.
- Automated workflows may lose recovery information.
- Operational reliability decreases.

---

## 04. Healthy AWS Architecture

```text
                 Order Application
                        |
                        v
                  PutEvents API
                        |
                        v
                Custom Event Bus
                        |
                        v
                EventBridge Rule
                   ENABLED
                        |
                        v
                  Event Matches
                        |
                        v
                Primary SQS Target
                        |
                 +------+------+
                 |             |
              Success        Failure
                 |             |
                 v             v
             Main Queue    Retry Handling
                               |
                               v
                          Diagnostic DLQ
                               |
                               v
                      Failed Event Stored
```

### Component Responsibilities

| Component | Purpose |
|---|---|
| Application | Publishes order events |
| EventBridge Bus | Accepts application events |
| EventBridge Rule | Selects matching events |
| SQS Target | Receives successful deliveries |
| Main Queue Policy | Authorizes normal delivery |
| EventBridge Retry Policy | Controls retries |
| Diagnostic DLQ | Preserves eligible failed events |
| DLQ Resource Policy | Authorizes failure delivery |
| CloudWatch | Records invocation and DLQ metrics |

---

## 05. Faulty AWS Architecture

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
                  Pattern Matches
                        |
                        v
                 Primary SQS Queue
                        |
                        X
                 Delivery Denied
                        |
                        v
                 EventBridge DLQ
                        |
                        X
               Incorrect SourceArn
                        |
                        v
                 DLQ Transfer Fails
                        |
                        v
             CloudWatch Failure Metric
```

### Failure Classification

| Layer | Condition |
|---|---|
| Event publication | Healthy |
| EventBridge rule | Healthy |
| Event pattern | Correct |
| Main SQS target | Deliberately unauthorized |
| DLQ ARN | Correct |
| DLQ resource | Exists |
| DLQ policy | Incorrect |
| DLQ transfer | Fails |
| Root cause | Wrong DLQ SourceArn |

### Important Distinction

A primary target failure is one problem.

A DLQ delivery failure is another.

Both require separate monitoring and investigation.

---

## 06. Understanding EventBridge Dead-Letter Queues

An EventBridge target DLQ is an SQS Standard queue configured to receive eligible events that EventBridge cannot deliver to a target.

### Target Configuration

EventBridge targets support a `DeadLetterConfig` field.

Example:

```json
{
  "Id": "OrderQueueTarget",
  "Arn": "arn:aws:sqs:us-east-1:123456789012:orders",
  "DeadLetterConfig": {
    "Arn": "arn:aws:sqs:us-east-1:123456789012:orders-dlq"
  }
}
```

The account number is illustrative.

### What a DLQ Provides

- Failed-event preservation.
- Error metadata.
- Incident investigation evidence.
- Controlled recovery opportunities.
- Better operational visibility.

### What a DLQ Does Not Provide

- Automatic repair of destination permissions.
- Automatic replay of failed messages.
- Guaranteed preservation when its own permissions are broken.
- Guaranteed recovery of events that were never successfully stored.

### Important Difference

An EventBridge target DLQ is configured on the EventBridge target.

It is different from an SQS queue's `RedrivePolicy`.

---

## 07. EventBridge Retry Policies

EventBridge supports retry handling for eligible target failures.

### Relevant Settings

| Setting | Purpose |
|---|---|
| MaximumRetryAttempts | Maximum retry attempts |
| MaximumEventAgeInSeconds | Maximum event age for retry handling |

### Lab Configuration

```json
{
  "MaximumRetryAttempts": 0,
  "MaximumEventAgeInSeconds": 60
}
```

The lab uses zero retries to simplify controlled failure investigation.

### Production Recommendation

For critical applications, configure retries according to business requirements.

Transient failures may recover through retries.

Permanent authorization failures typically require configuration changes.

### Important

When retry handling ends and delivery remains unsuccessful, EventBridge can attempt to send the event to the configured DLQ.

If the DLQ also rejects the event, the normal DLQ-based recovery path is unavailable.

---

## 08. Understanding DLQ Resource-Based Permissions

The DLQ must authorize EventBridge to send messages.

### Required Authorization

```text
Principal = events.amazonaws.com

Action = sqs:SendMessage

Resource = Diagnostic DLQ ARN

Condition:
  aws:SourceArn = Correct EventBridge Rule ARN
```

### Healthy Policy Logic

```text
EventBridge Rule ARN
        |
        v
SQS DLQ Policy
        |
        v
SourceArn Matches
        |
        v
SendMessage Allowed
        |
        v
Failed Event Stored
```

### Faulty Policy Logic

```text
EventBridge Rule ARN
        |
        v
SQS DLQ Policy
        |
        v
SourceArn Does Not Match
        |
        X
No Applicable Allow
        |
        v
DLQ Transfer Denied
```

### Security Benefit

Using `aws:SourceArn` prevents unrelated EventBridge rules from sending messages under the intended authorization statement.

---

## 09. Understanding CloudWatch DLQ Metrics

Important metrics include:

| Metric | Meaning |
|---|---|
| TriggeredRules | Rule trigger activity |
| Invocations | Target invocation activity |
| FailedInvocations | Failed target invocations |
| InvocationsSentToDlq | Failed events sent to a DLQ |
| InvocationsFailedToBeSentToDlq | Failed attempts to transfer events to a DLQ |

### Most Important Lab Metric

```text
InvocationsFailedToBeSentToDlq
```

This metric helps identify a broken failure-preservation mechanism.

### Production Monitoring

```text
DLQ Transfer Failure
        |
        v
CloudWatch Metric
        |
        v
CloudWatch Alarm
        |
        v
Operations Notification
        |
        v
Investigate DLQ Permissions
```

### Important

An empty DLQ does not prove the primary target is healthy.

It may indicate:

- No failures occurred.
- Failure processing is still underway.
- The DLQ configuration is missing.
- The DLQ permissions are incorrect.
- DLQ delivery failed.

---

## 10. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Bash.
- jq.
- Valid AWS credentials.

### Relevant AWS IAM Actions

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
cloudwatch:ListMetrics
```

These are relevant actions, not a complete IAM policy.

### Safety Requirements

- Use dedicated Lab 07 resources only.
- Verify AWS account and Region.
- Do not modify production SQS queue policies.
- Preserve the working policies before fault injection.
- Use fabricated order events.
- Keep private evidence out of GitHub.
- Verify recovery before cleanup.
- Inspect DLQ messages before deletion.
- Delete temporary resources when finished.

---

## 11. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-eventbridge-troubleshooting-labs

mkdir -p 07-dead-letter-queue-configuration

cd 07-dead-letter-queue-configuration

mkdir -p evidence
```

### Step 2 — Verify Tools

```bash
aws --version

jq --version

aws sts get-caller-identity
```

### Step 3 — Install jq If Necessary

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

export BUS_NAME="eb-lab07-order-bus"
export RULE_NAME="eb-lab07-order-rule"

export QUEUE_NAME="eb-lab07-order-queue"
export DLQ_NAME="eb-lab07-target-dlq"

export TARGET_ID="OrderQueueTarget"

export PROJECT_TAG="EventBridge-Troubleshooting-Lab07"

export BUS_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:event-bus/${BUS_NAME}"

export RULE_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:rule/${BUS_NAME}/${RULE_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"

export DLQ_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${DLQ_NAME}"

export WRONG_RULE_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:rule/${BUS_NAME}/eb-lab07-wrong-rule"
```

### Step 5 — Verify Variables

```bash
echo "$ACCOUNT_ID"
echo "$BUS_ARN"
echo "$RULE_ARN"
echo "$QUEUE_ARN"
echo "$DLQ_ARN"
echo "$WRONG_RULE_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Private AWS troubleshooting evidence
evidence/

# Generated account-specific queue policies
queue-policy-healthy.json
queue-policy-faulty.json
dlq-policy-healthy.json
dlq-policy-faulty.json

# Generated AWS configurations
queue-attributes.json
dlq-attributes.json
target.json

# Local resource configuration
lab07-resources.env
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

### Check Primary SQS Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

### Check Diagnostic DLQ

```bash
aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --region "$AWS_REGION"
```

### Expected Result

For a fresh lab, these commands should return resource-not-found responses.

If any resource already exists, verify that it belongs to your test environment before proceeding.

---

## 13. Create the EventBridge Event Bus

### Step 1 — Create the Custom Bus

```bash
aws events create-event-bus \
  --name "$BUS_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/bus-created.json
```

### Step 2 — Describe the Bus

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

The custom EventBridge bus is available for application events.

---

## 14. Create the Primary SQS Queue and DLQ

### Step 1 — Create Primary Queue

```bash
aws sqs create-queue \
  --queue-name "$QUEUE_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/main-queue-created.json
```

### Step 2 — Retrieve Primary Queue URL

```bash
export QUEUE_URL=$(aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 3 — Verify Main Queue

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names QueueArn \
  --region "$AWS_REGION" \
  > evidence/main-queue-baseline.json
```

```bash
jq -e \
  --arg arn "$QUEUE_ARN" \
  '.Attributes.QueueArn == $arn' \
  evidence/main-queue-baseline.json
```

Expected:

```text
true
```

### Step 4 — Create Diagnostic DLQ

```bash
aws sqs create-queue \
  --queue-name "$DLQ_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/dlq-created.json
```

### Step 5 — Retrieve DLQ URL

```bash
export DLQ_URL=$(aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 6 — Verify DLQ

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

Two dedicated SQS queues exist:

- Primary queue for normal EventBridge target delivery.
- Diagnostic DLQ for failed delivery records.

---

## 15. Create the EventBridge Rule

### Step 1 — Create `event-pattern.json`

```bash
cat > event-pattern.json <<'EOF'
{
  "source": ["com.lab07.orders"],
  "detail-type": ["OrderCreated"]
}
EOF
```

### Step 2 — Validate JSON

```bash
jq . event-pattern.json
```

### Step 3 — Create Enabled Rule

```bash
aws events put-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --event-pattern file://event-pattern.json \
  --state ENABLED \
  --description "Lab 07 EventBridge DLQ configuration investigation" \
  --region "$AWS_REGION" \
  > evidence/rule-created.json
```

### Step 4 — Verify Rule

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

### Expected Outcome

An enabled EventBridge rule matches `OrderCreated` events from `com.lab07.orders`.

---

## 16. Configure Healthy Resource-Based Policies

### Step 1 — Create Primary Queue Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowEventBridgeLab07Main",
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
  }' > queue-policy-healthy.json
```

### Step 2 — Apply Primary Queue Policy

```bash
jq -n \
  --arg policy "$(jq -c . queue-policy-healthy.json)" \
  '{Policy:$policy}' > queue-attributes.json

aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 3 — Create Healthy DLQ Policy

```bash
jq -n \
  --arg dlq "$DLQ_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowEventBridgeLab07DLQ",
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
  }' > dlq-policy-healthy.json
```

### Step 4 — Apply DLQ Policy

```bash
jq -n \
  --arg policy "$(jq -c . dlq-policy-healthy.json)" \
  '{Policy:$policy}' > dlq-attributes.json

aws sqs set-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attributes file://dlq-attributes.json \
  --region "$AWS_REGION"
```

### Step 5 — Retrieve Both Policies

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/main-policy-baseline.json
```

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/dlq-policy-baseline.json
```

### Step 6 — Validate Primary Queue Authorization

```bash
jq -r '.Attributes.Policy' \
  evidence/main-policy-baseline.json |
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

### Step 7 — Validate DLQ Authorization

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

for both checks.

### Security Finding

Both queues authorize the intended EventBridge rule, and each queue has an independent resource-based policy.

---

## 17. Attach the EventBridge Target and DLQ

### Step 1 — Create `target.json`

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
  > evidence/target-created.json
```

### Step 3 — Verify API Response

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/target-created.json
```

Expected:

```text
true
```

### Step 4 — Retrieve Target

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/target-baseline.json
```

### Step 5 — Verify Target and DLQ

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
' evidence/target-baseline.json
```

Expected:

```text
true
```

### Target Configuration

| Setting | Value |
|---|---|
| Target | Primary SQS queue |
| DLQ | Diagnostic SQS queue |
| Maximum Retry Attempts | 0 |
| Maximum Event Age | 60 seconds |

These retry settings simplify controlled testing. Production systems should choose appropriate values for transient target failures.

---

## 18. Establish Healthy Baseline — ORD-7001

### Step 1 — Create Baseline Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab07.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-7001",
      phase: "BASELINE"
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

### Step 4 — Receive from Primary Queue

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/baseline-receive.json
```

### Step 5 — Verify ORD-7001

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(.detail.order_id == "ORD-7001")
  ]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

Repeat the receive operation if the message is not yet available.

### Step 6 — Capture EventId

```bash
export BASELINE_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/baseline-publish.json)
```

### Step 7 — Verify EventId Correlation

```bash
jq -e \
  --arg id "$BASELINE_ID" '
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

### Step 8 — Delete Verified Message

```bash
export BASELINE_RECEIPT=$(jq -r \
  --arg id "$BASELINE_ID" '
  .Messages[]?
  | select((.Body | fromjson | .id) == $id)
  | .ReceiptHandle
' evidence/baseline-receive.json)

test -n "$BASELINE_RECEIPT" || {
  echo "Baseline delivery not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$BASELINE_RECEIPT" \
  --region "$AWS_REGION"
```

### Baseline Summary

| Component | Expected |
|---|---|
| EventBridge Rule | ENABLED |
| Event Pattern | Correct |
| Primary Queue | Healthy |
| Primary Policy | Correct |
| Diagnostic DLQ | Healthy |
| DLQ Policy | Correct |
| ORD-7001 | Delivered to primary queue |

**Do not begin fault injection until ORD-7001 has been verified.**

---

## 19. Simulate Primary Target Failure — ORD-7002

We first break the main queue authorization while keeping the DLQ healthy.

### Step 1 — Create Faulty Main Queue Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg wrong "$WRONG_RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowWrongRuleOnly",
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
  }' > queue-policy-faulty.json
```

### Step 2 — Apply Faulty Main Queue Policy

```bash
jq -n \
  --arg policy "$(jq -c . queue-policy-faulty.json)" \
  '{Policy:$policy}' > queue-attributes.json

aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Active Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/main-policy-faulty.json
```

### Step 4 — Validate the Incorrect SourceArn

```bash
jq -r '.Attributes.Policy' \
  evidence/main-policy-faulty.json |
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

### Step 5 — Create ORD-7002

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab07.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-7002",
      phase: "TARGET_FAILURE_DLQ_HEALTHY"
    } | tojson),
    EventBusName: $bus
  }]' > dlq-healthy-event.json
```

Allow the queue policy change to propagate before publishing.

### Step 6 — Publish ORD-7002

```bash
aws events put-events \
  --entries file://dlq-healthy-event.json \
  --region "$AWS_REGION" \
  > evidence/dlq-healthy-publish.json
```

### Step 7 — Capture EventId

```bash
jq -e '
  .FailedEntryCount == 0
  and .Entries[0].EventId != null
' evidence/dlq-healthy-publish.json

export DLQ_HEALTHY_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/dlq-healthy-publish.json)
```

### Step 8 — Receive Failed Event from DLQ

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-attribute-names All \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/dlq-healthy-receive.json
```

### Step 9 — Verify ORD-7002

```bash
jq -e \
  --arg id "$DLQ_HEALTHY_ID" '
  [
    .Messages[]?
    | .Body | fromjson
    | select(.id == $id)
  ]
  | length > 0
' evidence/dlq-healthy-receive.json
```

Expected if DLQ delivery succeeds:

```text
true
```

Repeat the receive operation if necessary.

### Step 10 — Inspect Error Information

```bash
jq '
  .Messages[]?
  | {
      event: (.Body | fromjson?),
      error_code:
        .MessageAttributes.ERROR_CODE.StringValue,
      error_message:
        .MessageAttributes.ERROR_MESSAGE.StringValue,
      rule_arn:
        .MessageAttributes.RULE_ARN.StringValue,
      target_arn:
        .MessageAttributes.TARGET_ARN.StringValue
    }
' evidence/dlq-healthy-receive.json
```

A permissions-related error such as `NO_PERMISSIONS` is possible.

Use the actual AWS response for evidence.

### Step 11 — Delete Verified DLQ Message

After preserving the diagnostic information:

```bash
export DLQ_HEALTHY_RECEIPT=$(jq -r \
  --arg id "$DLQ_HEALTHY_ID" '
  .Messages[]?
  | select((.Body | fromjson | .id) == $id)
  | .ReceiptHandle
' evidence/dlq-healthy-receive.json)

test -n "$DLQ_HEALTHY_RECEIPT" || {
  echo "Healthy DLQ delivery not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$DLQ_URL" \
  --receipt-handle "$DLQ_HEALTHY_RECEIPT" \
  --region "$AWS_REGION"
```

### Expected Result

```text
Primary Target: FAILED
        |
        v
Diagnostic DLQ: HEALTHY
        |
        v
ORD-7002 Preserved
```

We have established that the diagnostic DLQ works before fault injection.

---

## 20. Fault Injection — Break the DLQ Policy

This is the main incident in Lab 07.

The primary target remains broken.

We now deliberately remove effective DLQ authorization by changing the SourceArn condition to reference the wrong EventBridge rule.

### Step 1 — Back Up DLQ Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/dlq-policy-before-fault.json
```

### Step 2 — Create Faulty DLQ Policy

```bash
jq -n \
  --arg dlq "$DLQ_ARN" \
  --arg wrong "$WRONG_RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowWrongEventBridgeRuleDLQ",
        Effect: "Allow",
        Principal: {
          Service: "events.amazonaws.com"
        },
        Action: "sqs:SendMessage",
        Resource: $dlq,
        Condition: {
          ArnEquals: {
            "aws:SourceArn": $wrong
          }
        }
      }
    ]
  }' > dlq-policy-faulty.json
```

### Step 3 — Compare Policies

```bash
diff -u \
  dlq-policy-healthy.json \
  dlq-policy-faulty.json
```

The important difference:

```text
Healthy:
aws:SourceArn = eb-lab07-order-rule

Faulty:
aws:SourceArn = eb-lab07-wrong-rule
```

### Step 4 — Apply Faulty DLQ Policy

```bash
jq -n \
  --arg policy "$(jq -c . dlq-policy-faulty.json)" \
  '{Policy:$policy}' > dlq-attributes.json

aws sqs set-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attributes file://dlq-attributes.json \
  --region "$AWS_REGION"
```

### Step 5 — Retrieve Active DLQ Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/dlq-policy-faulty.json
```

### Step 6 — Verify Incorrect SourceArn

```bash
jq -r '.Attributes.Policy' \
  evidence/dlq-policy-faulty.json |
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

### Step 7 — Verify No Matching Allow for the Real Rule

```bash
jq -r '.Attributes.Policy' \
  evidence/dlq-policy-faulty.json |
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

### Fault Configuration Summary

| Component | State |
|---|---|
| EventBridge Rule | ENABLED |
| Event Pattern | Correct |
| Primary Queue | Exists |
| Primary Queue Policy | Incorrect |
| Diagnostic DLQ | Exists |
| DLQ Policy | Incorrect |
| Primary Delivery | Expected failure |
| DLQ Transfer | Expected failure |

Allow the resource policy change to propagate before publishing the fault event.

---

## 21. Reproduce the DLQ Failure — ORD-7003

### Step 1 — Create Fault Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab07.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-7003",
      phase: "DLQ_FAILURE"
    } | tojson),
    EventBusName: $bus
  }]' > fault-event.json
```

### Step 2 — Record Incident Time

```bash
export FAULT_TIME=$(date -u '+%Y-%m-%dT%H:%M:%SZ')

printf '%s\n' "$FAULT_TIME" \
  > evidence/fault-start.txt
```

### Step 3 — Publish ORD-7003

```bash
aws events put-events \
  --entries file://fault-event.json \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json
```

### Step 4 — Verify Publication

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

### Step 5 — Capture EventId

```bash
export FAULT_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/fault-publish.json)

echo "$FAULT_ID"
```

### Step 6 — Check Primary Queue

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-main-receive.json
```

### Step 7 — Check Whether ORD-7003 Arrived

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson?
    | select(.detail.order_id == "ORD-7003")
  ]
  | length == 0
' evidence/fault-main-receive.json
```

Expected after the faulty policy becomes effective:

```text
true
```

### Step 8 — Check Diagnostic DLQ

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-attribute-names All \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-dlq-receive.json
```

### Step 9 — Check Whether ORD-7003 Was Preserved

```bash
jq -e \
  --arg id "$FAULT_ID" '
  [
    .Messages[]?
    | .Body | fromjson?
    | select(.id == $id)
  ]
  | length == 0
' evidence/fault-dlq-receive.json
```

Expected if DLQ delivery is denied:

```text
true
```

### Fault Observation

```text
ORD-7003 Published
        |
        v
EventBridge Rule Matches
        |
        v
Primary Target Delivery Fails
        |
        v
DLQ Transfer Attempt
        |
        X
DLQ Permission Denied
```

### Important Evidence Limitation

A single empty SQS poll does not prove permanent event loss.

The incorrect resource policy, previous successful DLQ test, and CloudWatch DLQ failure metrics together establish much stronger incident evidence.

---

## 22. Investigate CloudWatch DLQ Metrics

This section demonstrates how to monitor whether EventBridge successfully transfers failed events to its DLQ.

### Relevant Metrics

| Metric | Description |
|---|---|
| FailedInvocations | Failed target invocations |
| InvocationsSentToDlq | Failed events sent to a DLQ |
| InvocationsFailedToBeSentToDlq | Events that could not be transferred to a DLQ |

### Step 1 — Configure Monitoring Window

```bash
export START_TIME=$(date -u -d '60 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 2 — Discover Available Metrics

```bash
aws cloudwatch list-metrics \
  --namespace AWS/Events \
  --region "$AWS_REGION" \
  > evidence/eventbridge-metric-discovery.json
```

```bash
jq '
  .Metrics[]
  | select(
      .MetricName == "FailedInvocations"
      or .MetricName == "InvocationsSentToDlq"
      or .MetricName == "InvocationsFailedToBeSentToDlq"
    )
' evidence/eventbridge-metric-discovery.json
```

### Step 3 — Query Failed DLQ Transfers

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Events \
  --metric-name InvocationsFailedToBeSentToDlq \
  --dimensions \
    Name=EventBusName,Value="$BUS_NAME" \
    Name=RuleName,Value="$RULE_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/dlq-delivery-failures.json
```

### Step 4 — Query Successful DLQ Transfers

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Events \
  --metric-name InvocationsSentToDlq \
  --dimensions \
    Name=EventBusName,Value="$BUS_NAME" \
    Name=RuleName,Value="$RULE_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/successful-dlq-deliveries.json
```

### Step 5 — Query Failed Target Invocations

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Events \
  --metric-name FailedInvocations \
  --dimensions \
    Name=EventBusName,Value="$BUS_NAME" \
    Name=RuleName,Value="$RULE_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/failed-target-invocations.json
```

### Step 6 — Inspect Metrics

```bash
jq '.Datapoints' \
  evidence/dlq-delivery-failures.json

jq '.Datapoints' \
  evidence/successful-dlq-deliveries.json

jq '.Datapoints' \
  evidence/failed-target-invocations.json
```

### Expected Interpretation

| Metric | Healthy DLQ Phase | Broken DLQ Phase |
|---|---|---|
| FailedInvocations | Target failure | Target failure |
| InvocationsSentToDlq | Successful DLQ delivery possible | No new successful transfer expected |
| InvocationsFailedToBeSentToDlq | No new failure expected | Failure activity expected |

### Important Observability Note

AWS also supports newer custom-bus observability using `AWS/EventsV2`. CloudWatch metrics can differ by EventBridge resource type and available metric dimensions.

If a classic `AWS/Events` query returns no datapoints, inspect `list-metrics` and the custom event bus's monitoring configuration rather than assuming that the workflow succeeded.

Metrics can be delayed, and activity from multiple test phases may be included in the same monitoring window.

### Production Monitoring Lesson

A healthy primary target and a healthy DLQ must be monitored separately.

**An empty DLQ is not evidence that the DLQ is functional.**

---

## 23. Investigate the Root Cause

### Step 1 — Verify Rule Configuration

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

Expected: `ENABLED`.

### Step 2 — Verify Target and DLQ Configuration

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/target-investigation.json
```

```bash
jq '.Targets[] | {
  Id,
  Arn,
  DeadLetterConfig,
  RetryPolicy
}' evidence/target-investigation.json
```

### Step 3 — Verify DLQ ARN

```bash
jq -e \
  --arg dlq "$DLQ_ARN" '
  [
    .Targets[]
    | select(.DeadLetterConfig.Arn == $dlq)
  ]
  | length == 1
' evidence/target-investigation.json
```

Expected:

```text
true
```

### Step 4 — Verify DLQ Exists

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names QueueArn Policy \
  --region "$AWS_REGION" \
  > evidence/dlq-investigation.json
```

### Step 5 — Inspect the Active Policy

```bash
jq -r '.Attributes.Policy' \
  evidence/dlq-investigation.json | jq .
```

### Step 6 — Extract Configured SourceArn

```bash
export CONFIGURED_SOURCE_ARN=$(jq -r \
  '.Attributes.Policy' \
  evidence/dlq-investigation.json |
jq -r '
  .Statement[]
  | select(.Sid == "AllowWrongEventBridgeRuleDLQ")
  | .Condition.ArnEquals["aws:SourceArn"]
')
```

### Step 7 — Compare ARNs

```bash
echo "Actual EventBridge rule: $RULE_ARN"

echo "DLQ policy SourceArn:    $CONFIGURED_SOURCE_ARN"

if [[ "$CONFIGURED_SOURCE_ARN" != "$RULE_ARN" ]]; then
  echo "ROOT CAUSE FOUND"
  echo "The DLQ policy references an incorrect EventBridge rule."
fi
```

Expected:

```text
ROOT CAUSE FOUND
The DLQ policy references an incorrect EventBridge rule.
```

### Investigation Summary

| Component | Finding |
|---|---|
| EventBridge Bus | Healthy |
| Rule State | ENABLED |
| Event Pattern | Correct |
| Primary Target ARN | Correct |
| Primary Target Policy | Deliberately broken |
| DLQ Resource | Exists |
| DLQ ARN | Correct |
| DLQ Policy | Incorrect |
| DLQ SourceArn | Wrong rule |
| Root Cause | DLQ authorization failure |

---

## 24. Root Cause Analysis — Five Whys

### Primary Root Cause

The diagnostic SQS DLQ's resource-based policy references the wrong EventBridge rule ARN.

### Five Whys

**Why 1 — Why wasn't ORD-7003 preserved in the DLQ?**

EventBridge could not successfully send the failed event to the diagnostic queue.

**Why 2 — Why did DLQ transfer fail?**

The queue policy did not authorize the intended EventBridge rule.

**Why 3 — Why wasn't the rule authorized?**

The `aws:SourceArn` condition referenced `eb-lab07-wrong-rule`.

**Why 4 — Why was this a significant reliability problem?**

The primary destination was already failing, and the secondary event-preservation mechanism also failed.

**Why 5 — How could production teams prevent this?**

Use infrastructure as code, validate DLQ resource policies, monitor failed DLQ transfers, and test failure recovery regularly.

### Root Cause Diagram

```text
Primary Target Failure
         |
         v
EventBridge Attempts DLQ Delivery
         |
         v
SQS DLQ Resource Policy
         |
         v
Incorrect aws:SourceArn
         |
         X
No Applicable Permission
         |
         v
DLQ Transfer Fails
         |
         v
CloudWatch Failure Metric
```

### Classification

| Category | Finding |
|---|---|
| Failure Type | DLQ authorization |
| Faulty Resource | SQS DLQ policy |
| Incorrect Condition | aws:SourceArn |
| Required Action | sqs:SendMessage |
| Required Principal | events.amazonaws.com |
| Target DLQ ARN | Correct |
| Remediation | Restore exact rule ARN |
| Reliability Risk | Failure events not preserved in the DLQ |

---

## 25. Remediation — Restore DLQ Authorization

We first repair the DLQ while leaving the primary target broken.

This verifies the recovery mechanism independently.

### Step 1 — Generate Healthy DLQ Attributes

```bash
jq -n \
  --arg policy "$(jq -c . dlq-policy-healthy.json)" \
  '{Policy:$policy}' > dlq-attributes.json
```

### Step 2 — Restore DLQ Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attributes file://dlq-attributes.json \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Repaired Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/dlq-policy-restored.json
```

### Step 4 — Verify Permission

```bash
jq -r '.Attributes.Policy' \
  evidence/dlq-policy-restored.json |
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

### Remediation Result

```text
EventBridge Rule
       |
       v
Primary Target Still Fails
       |
       v
Restored DLQ Policy
       |
       v
Failed Events Can Be Preserved
```

Allow the policy update to propagate before testing recovery.

---

## 26. Verify DLQ Recovery — ORD-7004

### Step 1 — Create Recovery Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab07.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-7004",
      phase: "DLQ_RECOVERY"
    } | tojson),
    EventBusName: $bus
  }]' > dlq-recovery-event.json
```

### Step 2 — Publish

```bash
aws events put-events \
  --entries file://dlq-recovery-event.json \
  --region "$AWS_REGION" \
  > evidence/dlq-recovery-publish.json
```

### Step 3 — Verify Publication

```bash
jq -e '
  .FailedEntryCount == 0
  and .Entries[0].EventId != null
' evidence/dlq-recovery-publish.json
```

Expected:

```text
true
```

### Step 4 — Capture EventId

```bash
export DLQ_RECOVERY_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/dlq-recovery-publish.json)
```

### Step 5 — Receive from the Repaired DLQ

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-attribute-names All \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/dlq-recovery-receive.json
```

### Step 6 — Verify ORD-7004

```bash
jq -e \
  --arg id "$DLQ_RECOVERY_ID" '
  [
    .Messages[]?
    | .Body | fromjson
    | select(.id == $id)
  ]
  | length > 0
' evidence/dlq-recovery-receive.json
```

Expected:

```text
true
```

Repeat the receive operation if necessary.

### Step 7 — Inspect Diagnostic Attributes

```bash
jq '
  .Messages[]?
  | {
      event: (.Body | fromjson?),
      error_code:
        .MessageAttributes.ERROR_CODE.StringValue,
      error_message:
        .MessageAttributes.ERROR_MESSAGE.StringValue
    }
' evidence/dlq-recovery-receive.json
```

### Step 8 — Delete the Verified DLQ Message

After preserving the evidence:

```bash
export DLQ_RECOVERY_RECEIPT=$(jq -r \
  --arg id "$DLQ_RECOVERY_ID" '
  .Messages[]?
  | select((.Body | fromjson | .id) == $id)
  | .ReceiptHandle
' evidence/dlq-recovery-receive.json)

test -n "$DLQ_RECOVERY_RECEIPT" || {
  echo "DLQ recovery not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$DLQ_URL" \
  --receipt-handle "$DLQ_RECOVERY_RECEIPT" \
  --region "$AWS_REGION"
```

### Recovery Result

```text
Primary Target: STILL FAILING
        |
        v
Diagnostic DLQ: REPAIRED
        |
        v
ORD-7004 Preserved
```

**Important:** Restoring DLQ permissions does not guarantee that ORD-7003 will automatically appear. If its DLQ transfer had already failed terminally, it may need to be recovered from another durable source.

---

## 27. Restore Primary Target and Verify Complete Recovery

### Step 1 — Restore Primary Queue Policy

```bash
jq -n \
  --arg policy "$(jq -c . queue-policy-healthy.json)" \
  '{Policy:$policy}' > queue-attributes.json

aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 2 — Verify Main Queue Authorization

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/main-policy-restored.json
```

```bash
jq -r '.Attributes.Policy' \
  evidence/main-policy-restored.json |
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

Allow the policy update to propagate.

### Step 3 — Create ORD-7005

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab07.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-7005",
      phase: "FULL_RECOVERY"
    } | tojson),
    EventBusName: $bus
  }]' > recovery-event.json
```

### Step 4 — Publish ORD-7005

```bash
aws events put-events \
  --entries file://recovery-event.json \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 5 — Capture EventId

```bash
jq -e '
  .FailedEntryCount == 0
  and .Entries[0].EventId != null
' evidence/recovery-publish.json

export RECOVERY_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/recovery-publish.json)
```

### Step 6 — Receive from Main Queue

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/recovery-receive.json
```

### Step 7 — Verify ORD-7005 and EventId

```bash
jq -e \
  --arg id "$RECOVERY_ID" '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .id == $id
        and .detail.order_id == "ORD-7005"
      )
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
  --arg id "$RECOVERY_ID" '
  .Messages[]?
  | select((.Body | fromjson | .id) == $id)
  | .ReceiptHandle
' evidence/recovery-receive.json)

test -n "$RECOVERY_RECEIPT" || {
  echo "Full recovery not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$RECOVERY_RECEIPT" \
  --region "$AWS_REGION"
```

### Final Verification Matrix

| Event | Main Queue Policy | DLQ Policy | Expected Result |
|---|---|---|---|
| ORD-7001 | Healthy | Healthy | Main queue |
| ORD-7002 | Broken | Healthy | DLQ |
| ORD-7003 | Broken | Broken | Neither destination observed |
| ORD-7004 | Broken | Restored | DLQ |
| ORD-7005 | Restored | Restored | Main queue |

### Complete Recovery

Both the primary target and diagnostic DLQ now have correct policies.

---

## 28. Cloud Security, Cost Management, and Cleanup

### Cloud Security Engineering Considerations

**Least Privilege:** Grant `sqs:SendMessage` only to the intended EventBridge rule.

**Service Principal:** Use `events.amazonaws.com` for classic EventBridge rule delivery.

**SourceArn Restriction:** Restrict SQS policies to the exact rule ARN.

**DLQ Monitoring:** Alert when EventBridge fails to transfer events into a DLQ.

**Evidence Retention:** Preserve failed-event records long enough for investigation and recovery.

**Encryption:** If using customer-managed KMS keys, configure the necessary permissions.

**Infrastructure as Code:** Use Terraform or CloudFormation to prevent accidental policy drift.

**Auditability:** Review relevant EventBridge and SQS changes through CloudTrail.

**Recovery Procedures:** Document how failed events are inspected, replayed, and deduplicated.

**Idempotency:** Ensure downstream consumers safely handle duplicate events.

### Cost Management

Potential charges include:

- EventBridge custom event ingestion.
- SQS API requests.
- SQS message storage.
- Applicable CloudWatch monitoring.

The small test volume reduces costs, but costs depend on current AWS pricing and account eligibility.

### Save Environment Variables

```bash
cat > lab07-resources.env <<EOF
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

chmod 600 lab07-resources.env
```

Restore later:

```bash
source lab07-resources.env
```

### Cleanup Step 1 — Verify Resource Tags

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

Confirm:

```text
Project = EventBridge-Troubleshooting-Lab07
```

### Cleanup Step 2 — Preserve DLQ Evidence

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

Determine whether any messages require additional investigation or recovery before deleting the queue.

### Cleanup Step 3 — Save Final DLQ Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/dlq-policy-final.json
```

### Cleanup Step 4 — Remove EventBridge Target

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

### Cleanup Step 5 — Delete EventBridge Rule

```bash
aws events delete-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Cleanup Step 6 — Delete Event Bus

```bash
aws events delete-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Cleanup Step 7 — Delete Primary Queue

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Cleanup Step 8 — Delete Diagnostic DLQ

Only after preserving or handling required failed-event records:

```bash
aws sqs delete-queue \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

### Cleanup Step 9 — Verify Deletion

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

Expected: resource-not-found responses after the deletion requests take effect.

### Cleanup Summary

| Resource | Expected State |
|---|---|
| EventBridge Bus | Deleted |
| EventBridge Rule | Deleted |
| SQS Target | Removed |
| Primary Queue | Deleted |
| Diagnostic DLQ | Deleted |
| Queue Policies | Removed with queues |
| Custom IAM Roles | None created |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Item | Finding |
|---|---|
| Incident ID | INC-EB-007 |
| AWS Service | EventBridge |
| Target Service | SQS |
| Failure Type | DLQ authorization |
| Primary Root Cause | Incorrect DLQ SourceArn |
| Expected Main Target Behavior | Delivery failure during fault |
| Expected DLQ Behavior | Transfer failure when policy broken |
| Remediation | Restore correct DLQ policy |
| Full Recovery | Restore main queue policy |
| Verification | EventId and queue receipt |
| Incident Status | Resolved after successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured AWS CLI and Bash |
| Event Bus | Created custom event bus |
| SQS | Created primary queue |
| DLQ | Created diagnostic queue |
| Rule | Created enabled rule |
| Policies | Configured healthy authorization |
| Target | Attached with DeadLetterConfig |
| Baseline | Delivered ORD-7001 |
| Target Fault | Broke primary queue permissions |
| DLQ Test | Preserved ORD-7002 |
| DLQ Fault | Broke diagnostic DLQ policy |
| Incident | ORD-7003 not observed in either queue |
| Investigation | Examined queue policies |
| Monitoring | Reviewed DLQ failure metrics |
| DLQ Remediation | Restored diagnostic policy |
| DLQ Recovery | Preserved ORD-7004 |
| Main Remediation | Restored primary policy |
| Full Recovery | Delivered ORD-7005 |
| Cleanup | Removed temporary resources |

This timeline describes the simulated lab workflow rather than measured production timestamps.

### Interview Questions and Answers

**Q1. What is an EventBridge target DLQ?**

An SQS queue configured to preserve eligible events that EventBridge cannot deliver to a target.

**Q2. What is the difference between an EventBridge DLQ and an SQS redrive DLQ?**

An EventBridge DLQ handles EventBridge target delivery failures. An SQS redrive DLQ handles messages that a queue consumer repeatedly fails to process.

**Q3. Why does an EventBridge DLQ need a resource policy?**

Because EventBridge must be authorized to send messages into the SQS queue.

**Q4. What service principal is used?**

`events.amazonaws.com`.

**Q5. What permission is needed?**

`sqs:SendMessage`.

**Q6. What does `aws:SourceArn` do?**

It restricts the authorization to the intended EventBridge rule.

**Q7. Why can the main target fail while the DLQ works?**

The primary queue and DLQ have separate resource-based policies.

**Q8. What happens if both the target and DLQ reject messages?**

The event may not be preserved through the configured DLQ path.

**Q9. What does `InvocationsFailedToBeSentToDlq` indicate?**

EventBridge could not transfer a failed invocation to its configured DLQ.

**Q10. What does `InvocationsSentToDlq` indicate?**

A failed invocation was successfully sent to the DLQ.

**Q11. Why is an empty DLQ not evidence of success?**

The DLQ may be empty because no failures occurred or because its own delivery mechanism failed.

**Q12. What is `DeadLetterConfig`?**

The EventBridge target setting that identifies the DLQ ARN.

**Q13. What information can EventBridge include in a DLQ message?**

The failed event and diagnostic attributes, including the error code, rule ARN, target ARN, and retry information.

**Q14. Does restoring DLQ permissions automatically recover every previously failed event?**

No.

**Q15. How do you test DLQ reliability?**

Create a controlled target failure, verify the failed event reaches the DLQ, and inspect diagnostic attributes.

**Q16. Why should a DLQ use message retention appropriate for incident response?**

Failed-event records need to remain available long enough for investigation and recovery.

**Q17. How can AWS KMS affect DLQ delivery?**

A customer-managed key may require additional authorization for EventBridge to deliver encrypted messages.

**Q18. How can Terraform help prevent DLQ errors?**

Terraform can manage target DLQ configuration and its resource-based policy together.

**Q19. What CloudWatch alarm would you recommend?**

An alarm for unexpected `InvocationsFailedToBeSentToDlq` activity, with appropriate aggregation and monitoring.

**Q20. How would you explain this incident in a Cloud Engineering interview?**

I configured a custom Amazon EventBridge bus, an enabled rule, an SQS target, and a diagnostic dead-letter queue.

I established a healthy baseline by sending ORD-7001 to the primary queue.

Next, I deliberately broke the primary queue policy while keeping the DLQ healthy. I verified that ORD-7002 was preserved in the DLQ with diagnostic error information.

Then I modified the DLQ policy to reference an incorrect EventBridge rule ARN.

With both the primary target and DLQ permissions broken, EventBridge could no longer use the expected failure-preservation path.

I investigated the queue resource policies, EventBridge target configuration, and CloudWatch DLQ failure metrics.

I restored the DLQ policy and verified that ORD-7004 reached it successfully.

Finally, I restored the main queue policy and verified ORD-7005 reached its intended destination.

This demonstrated EventBridge reliability troubleshooting, IAM authorization analysis, DLQ monitoring, root cause analysis, and production recovery.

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
│   ├── README.md
│   ├── .gitignore
│   ├── event-pattern.json
│   ├── target.json
│   ├── baseline-event.json
│   ├── dlq-healthy-event.json
│   ├── fault-event.json
│   ├── dlq-recovery-event.json
│   ├── recovery-event.json
│   ├── queue-policy-healthy.json
│   ├── queue-policy-faulty.json
│   ├── dlq-policy-healthy.json
│   ├── dlq-policy-faulty.json
│   ├── queue-attributes.json
│   ├── dlq-attributes.json
│   ├── lab07-resources.env
│   │
│   └── evidence/
│       ├── bus-created.json
│       ├── bus-baseline.json
│       ├── main-queue-created.json
│       ├── main-queue-baseline.json
│       ├── dlq-created.json
│       ├── dlq-baseline.json
│       ├── rule-created.json
│       ├── rule-baseline.json
│       ├── main-policy-baseline.json
│       ├── dlq-policy-baseline.json
│       ├── target-created.json
│       ├── target-baseline.json
│       ├── baseline-publish.json
│       ├── baseline-receive.json
│       ├── main-policy-faulty.json
│       ├── dlq-healthy-publish.json
│       ├── dlq-healthy-receive.json
│       ├── dlq-policy-before-fault.json
│       ├── dlq-policy-faulty.json
│       ├── fault-start.txt
│       ├── fault-publish.json
│       ├── fault-main-receive.json
│       ├── fault-dlq-receive.json
│       ├── eventbridge-metric-discovery.json
│       ├── dlq-delivery-failures.json
│       ├── successful-dlq-deliveries.json
│       ├── failed-target-invocations.json
│       ├── rule-investigation.json
│       ├── target-investigation.json
│       ├── dlq-investigation.json
│       ├── dlq-policy-restored.json
│       ├── dlq-recovery-publish.json
│       ├── dlq-recovery-receive.json
│       ├── main-policy-restored.json
│       ├── recovery-publish.json
│       ├── recovery-receive.json
│       ├── dlq-final-receive.json
│       ├── dlq-policy-final.json
│       └── target-removed.json
│
├── 08-event-archive-and-replay-troubleshooting/
├── 09-eventbridge-cross-account-event-failure/
└── 10-eventbridge-pipes-processing-failure/
```

### Recommended Public GitHub Structure

```text
07-dead-letter-queue-configuration/
├── README.md
├── .gitignore
├── event-pattern.json
├── baseline-event.json
├── dlq-healthy-event.json
├── fault-event.json
├── dlq-recovery-event.json
└── recovery-event.json
```

Generated account-specific queue policies, target configuration, environment variables, and private incident evidence are excluded from Git by default.

The README includes the commands needed to recreate them.

### Skills Demonstrated

- Amazon EventBridge.
- Custom event buses.
- EventBridge rules.
- Event patterns.
- SQS targets.
- EventBridge dead-letter queues.
- SQS Standard queues.
- Resource-based permissions.
- `events.amazonaws.com`.
- `sqs:SendMessage`.
- `aws:SourceArn`.
- EventBridge `DeadLetterConfig`.
- EventBridge retry policies.
- CloudWatch target invocation metrics.
- DLQ delivery failure monitoring.
- EventId correlation.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq.
- Controlled fault injection.
- Production incident investigation.
- Five Whys analysis.
- Root cause remediation.
- Cloud Security Engineering.
- AWS resource cleanup.

### Lessons Learned

This lab demonstrates that EventBridge target failure handling can itself fail because of incorrect DLQ authorization.

We created a custom event bus, an enabled EventBridge rule, a primary SQS target, and a diagnostic DLQ.

We verified normal delivery using ORD-7001.

Next, we deliberately broke the primary queue policy while keeping the DLQ healthy.

We confirmed that ORD-7002 reached the DLQ, proving that failed-event preservation worked.

Then we changed the DLQ policy's SourceArn to reference an incorrect EventBridge rule.

The primary target and diagnostic DLQ were both unable to receive the intended event.

We investigated the policies, target configuration, and CloudWatch DLQ failure metrics.

We restored the DLQ policy and verified successful delivery of ORD-7004.

Finally, we restored the main target policy and verified ORD-7005 reached the primary SQS queue.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-EB-007 |
| Scenario | DLQ Configuration Failure |
| Event Bus | eb-lab07-order-bus |
| Rule | eb-lab07-order-rule |
| Main Queue | eb-lab07-order-queue |
| Diagnostic DLQ | eb-lab07-target-dlq |
| Baseline | ORD-7001 delivered |
| Primary Fault | Main queue authorization broken |
| Healthy DLQ Test | ORD-7002 preserved |
| DLQ Fault | Incorrect SourceArn |
| Fault Event | ORD-7003 |
| Fault Observation | No delivery observed in either queue |
| Root Cause | DLQ resource-policy authorization |
| DLQ Remediation | Restore correct SourceArn |
| DLQ Recovery | ORD-7004 preserved |
| Primary Remediation | Restore main queue policy |
| Full Recovery | ORD-7005 delivered |
| Monitoring | DLQ failure metrics reviewed |
| Security | Least-privilege policies reviewed |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon EventBridge dead-letter queues provide an important reliability mechanism for event-driven applications.

However, simply configuring a DLQ is not enough.

The DLQ must exist, have the correct resource-based permissions, and successfully receive failed events.

Cloud Engineers and Cloud Security Engineers should monitor both primary target failures and DLQ transfer failures.

**Key Takeaway:** A DLQ is only useful when its delivery permissions work. Always verify failed-event preservation and monitor `InvocationsFailedToBeSentToDlq`.

---

## Official AWS Documentation

- [Amazon EventBridge User Guide](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-what-is.html)
- [EventBridge Dead-Letter Queues](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-rule-dlq.html)
- [EventBridge Retry Policies](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-rule-retry-policy.html)
- [EventBridge Monitoring](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-monitoring.html)
- [EventBridge Resource-Based Policies](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-use-resource-based.html)
- [Troubleshooting EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-troubleshooting.html)
- [AWS CLI — PutTargets](https://docs.aws.amazon.com/cli/latest/reference/events/put-targets.html)
- [AWS CLI — ListTargetsByRule](https://docs.aws.amazon.com/cli/latest/reference/events/list-targets-by-rule.html)
- [AWS CLI — SetQueueAttributes](https://docs.aws.amazon.com/cli/latest/reference/sqs/set-queue-attributes.html)
- [AWS CLI — GetQueueAttributes](https://docs.aws.amazon.com/cli/latest/reference/sqs/get-queue-attributes.html)
- [EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)