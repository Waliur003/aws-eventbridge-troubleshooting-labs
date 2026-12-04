# Lab 02 — Amazon EventBridge Incorrect Event Pattern

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to troubleshoot an Amazon EventBridge rule that fails to match incoming events because of an incorrect event pattern.

Amazon EventBridge is a serverless event-routing service used to connect applications, AWS services, and distributed systems.

EventBridge rules use JSON event patterns to determine which events should be routed to configured targets.

A successful `PutEvents` response does not guarantee that an EventBridge rule matched an event or delivered it to its destination.

In production, event pattern failures can happen because of:

- Incorrect event source.
- Incorrect detail type.
- Case-sensitive string mismatches.
- Missing event properties.
- Incorrect nested JSON fields.
- Incorrect matching operators.
- Different event data types.
- Events published to the wrong event bus.

In this lab, we create a working custom EventBridge event bus, configure an enabled rule, and attach an Amazon SQS queue as its target.

We verify a healthy baseline by publishing an order-created event and receiving it from SQS.

Next, we deliberately modify the rule's event pattern so that the `detail-type` contains the wrong capitalization.

The rule remains enabled, the SQS target stays attached, and the queue's permissions remain correct.

EventBridge continues accepting published events, but the rule does not match events with the incorrect pattern.

We investigate the problem using `DescribeRule`, `TestEventPattern`, AWS CLI, Bash, jq, and CloudWatch metrics.

Finally, we restore the correct event pattern, verify successful event delivery, review security considerations, and clean up temporary resources.

**Primary Learning Outcome:** Learn how to distinguish an EventBridge event pattern mismatch from a disabled rule or target invocation failure.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-EB-002 |
| Lab Name | Incorrect Event Pattern |
| Difficulty | Beginner–Intermediate |
| Primary AWS Service | Amazon EventBridge |
| Destination Service | Amazon SQS |
| Monitoring | Amazon CloudWatch |
| Supporting Service | AWS IAM |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| Event Bus | `eb-lab02-order-bus` |
| EventBridge Rule | `eb-lab02-order-rule` |
| SQS Queue | `eb-lab02-order-queue` |
| Target ID | `OrderQueueTarget` |
| Event Source | `com.lab02.orders` |
| Correct Detail Type | `OrderCreated` |
| Incorrect Detail Type | `ordercreated` |
| Required Order Status | `CREATED` |
| Rule State | ENABLED |
| Baseline Event | ORD-2001 |
| Fault Event | ORD-2002 |
| Recovery Event | ORD-2003 |
| Fault Injection | Incorrect event pattern |
| Root Cause | Case-sensitive `detail-type` mismatch |
| Remediation | Restore correct event pattern |
| Verification | TestEventPattern and SQS receipt |
| Project Tag | EventBridge-Troubleshooting-Lab02 |

### Incident Classification

**Category:** Event-Driven Application Integration Failure

**Affected Component:** EventBridge Event Pattern

**Failure Type:** Event Matching Misconfiguration

**Business Impact:** Order-created events are published successfully but are not selected for delivery to the order-processing queue.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon EventBridge custom event buses.
2. EventBridge event patterns.
3. EventBridge rules.
4. EventBridge targets.
5. Event source and detail type.
6. Nested JSON matching.
7. Exact string comparisons.
8. Case-sensitive matching.
9. EventBridge PutEvents API.
10. EventBridge PutRule API.
11. EventBridge DescribeRule API.
12. EventBridge TestEventPattern API.
13. EventBridge PutTargets API.
14. Amazon SQS integration.
15. SQS resource-based policies.
16. `events.amazonaws.com`.
17. `sqs:SendMessage`.
18. `aws:SourceArn`.
19. EventId correlation.
20. CloudWatch rule metrics.
21. Controlled fault injection.
22. Production incident reproduction.
23. AWS CLI troubleshooting.
24. Linux Bash.
25. jq JSON processing.
26. Root cause analysis.
27. Five Whys methodology.
28. Configuration remediation.
29. Cloud security engineering.
30. Resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce application publishes events whenever customers create orders.

These events are delivered to a custom EventBridge event bus.

An EventBridge rule matches order-created events and forwards them to an SQS queue.

A downstream order-processing service reads the messages from the queue.

### Expected Behavior

The application publishes:

```json
{
  "source": "com.lab02.orders",
  "detail-type": "OrderCreated",
  "detail": {
    "order_id": "ORD-2001",
    "status": "CREATED"
  }
}
```

The rule should match the event and send it to the SQS queue.

### Production Failure

A configuration deployment accidentally changes the rule's detail-type value.

Correct:

```json
{
  "detail-type": ["OrderCreated"]
}
```

Incorrect:

```json
{
  "detail-type": ["ordercreated"]
}
```

The event bus remains healthy.

The EventBridge rule remains enabled.

The SQS target is attached.

The SQS queue policy is correct.

However, the event pattern does not match the published event.

### Production Symptoms

- `PutEvents` succeeds.
- EventBridge returns an EventId.
- The EventBridge rule exists.
- Rule state remains ENABLED.
- The SQS target is configured.
- The queue policy is correct.
- Order-created events do not appear in SQS.
- `TestEventPattern` returns false for the deployed faulty pattern.

### Potential Business Impact

- Missing order-processing events.
- Delayed order fulfillment.
- Incomplete inventory updates.
- Disrupted event-driven workflows.
- Delayed security automation.
- Reduced application reliability.

### Incident Objective

Identify the mismatched event pattern, restore correct matching, and verify actual event delivery to SQS.

---

## 04. AWS Architecture

### Healthy Architecture

```text
                E-Commerce Application
                         |
                         v
                    PutEvents API
                         |
                         v
                 Custom Event Bus
                         |
                         v
                  EventBridge Rule
                    State: ENABLED
                         |
                         v
                 Correct Event Pattern
                  OrderCreated
                         |
                         v
                    Match Found
                         |
                         v
                      SQS Queue
                         |
                         v
                 ORD-2001 Received
```

### Faulty Architecture

```text
                E-Commerce Application
                         |
                         v
                    PutEvents API
                         |
                         v
                 Custom Event Bus
                         |
                         v
                  EventBridge Rule
                    State: ENABLED
                         |
                         v
                  Faulty Event Pattern
                    ordercreated
                         |
                         v
                  Actual Detail Type
                    OrderCreated
                         |
                         X
                     No Match
                         |
                         X
                      SQS Target
```

### Recovered Architecture

```text
                   EventBridge Bus
                         |
                         v
                  Enabled Rule
                         |
                         v
                Correct Event Pattern
                    OrderCreated
                         |
                         v
                   Event Matches
                         |
                         v
                      SQS Queue
                         |
                         v
                 ORD-2003 Received
```

### AWS Components

| Component | Purpose |
|---|---|
| Custom Event Bus | Receives application events |
| EventBridge Rule | Evaluates incoming events |
| Event Pattern | Defines matching criteria |
| EventBridge Target | Specifies the destination |
| Amazon SQS | Receives matching notifications |
| SQS Queue Policy | Authorizes EventBridge delivery |
| AWS IAM | Controls management operations |
| AWS STS | Verifies caller identity |
| CloudWatch | Monitors rule and target activity |
| AWS CLI | Performs administration |
| Bash | Runs troubleshooting commands |
| jq | Validates and processes JSON |

---

## 05. Understanding EventBridge Event Patterns

An EventBridge event pattern is a JSON document that describes which events should match a rule.

### Example Pattern

```json
{
  "source": ["com.lab02.orders"],
  "detail-type": ["OrderCreated"],
  "detail": {
    "status": ["CREATED"]
  }
}
```

### Matching Conditions

This pattern requires:

1. The `source` must equal `com.lab02.orders`.
2. The `detail-type` must equal `OrderCreated`.
3. The nested field `detail.status` must equal `CREATED`.

### Event Pattern Workflow

```text
Incoming Event
      |
      v
Compare Source
      |
      v
Compare Detail Type
      |
      v
Compare Detail Status
      |
   +--+--+
   |     |
 Match  No Match
   |     |
   v     v
Target  No Routing
```

### Important Concept

EventBridge requires all specified pattern fields to match.

A mismatch in one required field can prevent the entire event from matching.

---

## 06. Understanding Case-Sensitive Matching

EventBridge exact string matching is case-sensitive.

### Correct Match

```text
Published DetailType = OrderCreated

Rule detail-type = OrderCreated

Result = MATCH
```

### Incorrect Match

```text
Published DetailType = OrderCreated

Rule detail-type = ordercreated

Result = NO MATCH
```

### Other Examples

| Published Value | Pattern Value | Exact Match |
|---|---|---|
| OrderCreated | OrderCreated | Yes |
| OrderCreated | ordercreated | No |
| CREATED | CREATED | Yes |
| CREATED | created | No |
| com.lab02.orders | com.lab02.orders | Yes |
| com.lab02.orders | com.lab02.Orders | No |

### Security and Reliability Impact

Small configuration mistakes can disrupt event-driven workflows even when the event bus and destination services are healthy.

This matters especially for security alerts, automated remediation, and production monitoring.

---

## 07. Understanding Nested JSON Matching

EventBridge patterns can evaluate fields inside the `detail` object.

### Example Event

```json
{
  "source": "com.lab02.orders",
  "detail-type": "OrderCreated",
  "detail": {
    "order_id": "ORD-2001",
    "status": "CREATED",
    "environment": "production"
  }
}
```

### Match by Status

```json
{
  "detail": {
    "status": ["CREATED"]
  }
}
```

### Match by Environment

```json
{
  "detail": {
    "environment": ["production"]
  }
}
```

### Match by Multiple Conditions

```json
{
  "detail": {
    "status": ["CREATED"],
    "environment": ["production"]
  }
}
```

When multiple keys are included, the event must satisfy the requirements for each key.

### Production Lesson

Always inspect the actual event structure before writing or modifying an EventBridge pattern.

---

## 08. Understanding TestEventPattern

The `TestEventPattern` API evaluates a JSON event pattern against a sample event.

It helps engineers troubleshoot event matching without requiring the rule to invoke a real target.

### Concept

```text
Sample Event
      |
      v
TestEventPattern
      |
      v
Event Pattern
      |
   +--+--+
   |     |
 true   false
```

### Example Results

Matching event:

```json
{
  "Result": true
}
```

Nonmatching event:

```json
{
  "Result": false
}
```

### Limitations

`TestEventPattern` does not prove:

- The rule is enabled.
- The target is configured.
- The SQS policy is correct.
- A real event was delivered.
- The downstream application processed the event.

These conditions must be investigated separately.

---

## 09. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Bash.
- jq.
- Valid AWS credentials.

### Relevant AWS Permissions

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

These are relevant AWS actions rather than a complete IAM policy.

### Safety Requirements

- Use only dedicated Lab 02 resources.
- Verify AWS account and Region.
- Do not modify production rules.
- Use fabricated order events.
- Avoid creating unnecessary resources.
- Keep generated evidence private.
- Preserve the healthy configuration before fault injection.
- Verify recovery before cleanup.
- Delete temporary AWS resources.

### Project Tag

```text
Project = EventBridge-Troubleshooting-Lab02
```

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-eventbridge-troubleshooting-labs

mkdir -p 02-incorrect-event-pattern

cd 02-incorrect-event-pattern

mkdir -p evidence
```

### Step 2 — Verify Tools

```bash
aws --version
jq --version
aws sts get-caller-identity
```

### Step 3 — Install jq if Necessary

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

export BUS_NAME="eb-lab02-order-bus"
export RULE_NAME="eb-lab02-order-rule"
export QUEUE_NAME="eb-lab02-order-queue"
export TARGET_ID="OrderQueueTarget"

export PROJECT_TAG="EventBridge-Troubleshooting-Lab02"

export BUS_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:event-bus/${BUS_NAME}"

export RULE_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:rule/${BUS_NAME}/${RULE_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"
```

### Step 5 — Verify Variables

```bash
echo "$AWS_REGION"
echo "$ACCOUNT_ID"
echo "$BUS_ARN"
echo "$RULE_ARN"
echo "$QUEUE_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Private AWS troubleshooting evidence
evidence/

# Generated account-specific policies
sqs-queue-policy.json
queue-attributes.json

# Local resource configuration
lab02-resources.env

# Environment files
.env
.env.*

# Logs and credentials
*.log
*.pem
*.key

# Python
__pycache__/
*.pyc
.venv/
EOF
```

---

## 11. Verify Existing AWS Resources

### Step 1 — Check Event Bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Step 2 — Check SQS Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

### Expected Result

For a fresh lab, both commands should report resources that do not exist.

If an existing resource is found, verify ownership before proceeding.

---

## 12. Create the Custom EventBridge Bus

### Step 1 — Create Event Bus

```bash
aws events create-event-bus \
  --name "$BUS_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/bus-created.json
```

### Step 2 — Inspect Creation Response

```bash
jq . evidence/bus-created.json
```

### Step 3 — Describe Event Bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/bus-baseline.json
```

### Step 4 — Verify ARN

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

### Expected Result

The custom event bus is available for application events.

---

## 13. Create the SQS Target Queue

### Step 1 — Create SQS Queue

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

### Step 4 — Inspect

```bash
jq . evidence/queue-baseline.json
```

### Expected Result

A dedicated Standard SQS queue is available as the EventBridge target.

---

## 14. Create the Correct Event Pattern and Rule

### Step 1 — Create `correct-event-pattern.json`

```bash
cat > correct-event-pattern.json <<'EOF'
{
  "source": ["com.lab02.orders"],
  "detail-type": ["OrderCreated"],
  "detail": {
    "status": ["CREATED"]
  }
}
EOF
```

### Step 2 — Validate Pattern

```bash
jq . correct-event-pattern.json
```

### Step 3 — Create Enabled Rule

```bash
aws events put-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --event-pattern file://correct-event-pattern.json \
  --state ENABLED \
  --description "Lab 02 match order creation events" \
  --region "$AWS_REGION" \
  > evidence/rule-created.json
```

### Step 4 — Retrieve Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-baseline.json
```

### Step 5 — Verify State

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-baseline.json
```

Expected:

```text
true
```

### Step 6 — Inspect Event Pattern

```bash
jq -r '.EventPattern' \
  evidence/rule-baseline.json |
jq .
```

### Expected Result

The rule is enabled and uses the intended order-created event pattern.

---

## 15. Configure SQS Resource-Based Permissions

### Step 1 — Generate Queue Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowEventBridgeLab02Delivery",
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
  }' > sqs-queue-policy.json
```

### Step 2 — Inspect Policy

```bash
jq . sqs-queue-policy.json
```

### Step 3 — Prepare Queue Attributes

```bash
jq -n \
  --arg policy "$(jq -c . sqs-queue-policy.json)" \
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

### Step 5 — Capture Applied Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-baseline.json
```

### Step 6 — Verify Authorization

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

The SQS queue permits the intended EventBridge rule to send messages.

The queue policy will remain unchanged during fault injection.

---

## 16. Attach the SQS Target

### Step 1 — Create `targets.json`

```bash
jq -n \
  --arg id "$TARGET_ID" \
  --arg arn "$QUEUE_ARN" \
  '[{
    Id: $id,
    Arn: $arn
  }]' > targets.json
```

### Step 2 — Register Target

```bash
aws events put-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --targets file://targets.json \
  --region "$AWS_REGION" \
  > evidence/targets-created.json
```

### Step 3 — Verify API Result

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/targets-created.json
```

Expected:

```text
true
```

### Step 4 — List Rule Targets

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/targets-baseline.json
```

### Step 5 — Verify Target ARN

```bash
jq -e \
  --arg arn "$QUEUE_ARN" \
  --arg id "$TARGET_ID" '
  [
    .Targets[]
    | select(.Id == $id and .Arn == $arn)
  ]
  | length == 1
' evidence/targets-baseline.json
```

Expected:

```text
true
```

### Healthy Architecture

```text
Custom Event Bus
       |
       v
Enabled EventBridge Rule
       |
       v
Correct Event Pattern
       |
       v
SQS Target
       |
       v
Authorized SQS Queue
```

---

## 17. Establish Healthy Baseline — ORD-2001

### Step 1 — Create Baseline Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab02.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-2001",
      status: "CREATED"
    } | tojson),
    EventBusName: $bus
  }]' > baseline-event.json
```

### Step 2 — Inspect

```bash
jq . baseline-event.json
```

### Step 3 — Publish Event

```bash
aws events put-events \
  --entries file://baseline-event.json \
  --region "$AWS_REGION" \
  > evidence/baseline-publish.json
```

### Step 4 — Verify Publication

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

### Step 5 — Receive from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/baseline-receive.json
```

Repeat if the event has not arrived.

### Step 6 — Inspect Received Event

```bash
jq '.Messages[]?.Body | fromjson' \
  evidence/baseline-receive.json
```

### Step 7 — Verify ORD-2001

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .source == "com.lab02.orders"
        and .["detail-type"] == "OrderCreated"
        and .detail.order_id == "ORD-2001"
      )
  ]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

### Step 8 — Capture EventId

```bash
export BASELINE_EVENT_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/baseline-publish.json)
```

### Step 9 — Correlate EventId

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

### Step 10 — Delete Verified Message

```bash
export BASELINE_RECEIPT=$(jq -r \
  --arg id "$BASELINE_EVENT_ID" '
  .Messages[]?
  | select((.Body | fromjson | .id) == $id)
  | .ReceiptHandle
' evidence/baseline-receive.json)

if [[ -n "$BASELINE_RECEIPT" ]]; then

  aws sqs delete-message \
    --queue-url "$QUEUE_URL" \
    --receipt-handle "$BASELINE_RECEIPT" \
    --region "$AWS_REGION"

else

  echo "Baseline not verified. Do not inject fault."

fi
```

### Baseline Findings

| Component | Expected Result |
|---|---|
| Event Bus | Available |
| Rule | ENABLED |
| Event Pattern | Correct |
| Target | Attached |
| Queue Policy | Correct |
| PutEvents | Successful |
| ORD-2001 | Received |
| EventId Correlation | Verified |

**Do not inject the fault until the healthy baseline succeeds.**

---

## 18. Fault Injection — Incorrect Event Pattern

### Objective

Change only the event pattern's `detail-type` value.

Keep all other infrastructure unchanged.

### Step 1 — Create Faulty Pattern

```bash
cat > faulty-event-pattern.json <<'EOF'
{
  "source": ["com.lab02.orders"],
  "detail-type": ["ordercreated"],
  "detail": {
    "status": ["CREATED"]
  }
}
EOF
```

### Step 2 — Compare Patterns

```bash
diff -u \
  correct-event-pattern.json \
  faulty-event-pattern.json
```

Expected difference:

```diff
-  "detail-type": ["OrderCreated"],
+  "detail-type": ["ordercreated"],
```

### Step 3 — Save Current Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-before-fault.json
```

### Step 4 — Apply Faulty Pattern

```bash
aws events put-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --event-pattern file://faulty-event-pattern.json \
  --state ENABLED \
  --description "Lab 02 match order creation events" \
  --region "$AWS_REGION" \
  > evidence/fault-rule-update.json
```

### Step 5 — Retrieve Updated Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-after-fault.json
```

### Step 6 — Verify Rule Is Still Enabled

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-after-fault.json
```

Expected:

```text
true
```

### Step 7 — Verify Faulty Pattern

```bash
jq -r '.EventPattern' \
  evidence/rule-after-fault.json |
jq -e '.["detail-type"] == ["ordercreated"]'
```

Expected:

```text
true
```

### Step 8 — Verify Target Is Still Attached

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/targets-during-fault.json
```

```bash
jq -e \
  --arg arn "$QUEUE_ARN" '
  [.Targets[] | select(.Arn == $arn)]
  | length == 1
' evidence/targets-during-fault.json
```

Expected:

```text
true
```

### Fault Architecture

```text
Event Bus: Healthy
       |
       v
EventBridge Rule: ENABLED
       |
       v
Event Pattern: ordercreated
       |
       X
Published DetailType: OrderCreated
       |
       v
No Match
       |
       X
SQS Target
```

### Propagation Note

EventBridge rule updates may take time to propagate.

Reading the updated pattern confirms configuration state, but live matching behavior can be temporarily transitional.

Allow the update to become effective before interpreting the failed-delivery test.

---

## 19. Reproduce the Incident — ORD-2002

### Step 1 — Create Fault Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab02.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-2002",
      status: "CREATED"
    } | tojson),
    EventBusName: $bus
  }]' > fault-event.json
```

### Step 2 — Record Fault Time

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

### Step 5 — Poll SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-receive.json
```

### Step 6 — Inspect Response

```bash
jq . evidence/fault-receive.json
```

Possible empty result:

```json
{}
```

### Step 7 — Verify ORD-2002 Not Observed

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson?
    | select(.detail.order_id == "ORD-2002")
  ]
  | length == 0
' evidence/fault-receive.json
```

Expected after the faulty pattern is effective:

```text
true
```

### Evidence Limitation

An empty SQS receive response is supporting evidence, but it does not alone prove that EventBridge permanently discarded an event.

The active rule configuration and TestEventPattern comparison provide stronger root-cause evidence.

### Fault Findings

| Component | Expected Result |
|---|---|
| Event Bus | Healthy |
| PutEvents | Successful |
| Rule State | ENABLED |
| SQS Target | Attached |
| Queue Policy | Correct |
| Published DetailType | OrderCreated |
| Rule DetailType | ordercreated |
| Pattern Match | No |
| SQS Receipt | Not observed |
| Root Cause | Incorrect event pattern |

---

## 20. Investigate Using TestEventPattern

### Objective

Prove that the faulty event pattern does not match the sample event while the correct pattern does.

### Step 1 — Create Complete Test Event

```bash
jq -n \
  --arg account "$ACCOUNT_ID" \
  --arg region "$AWS_REGION" \
  '{
    version: "0",
    id: "11111111-2222-3333-4444-555555555555",
    account: $account,
    source: "com.lab02.orders",
    "detail-type": "OrderCreated",
    time: "2026-12-04T16:00:00Z",
    region: $region,
    resources: [],
    detail: {
      order_id: "ORD-2002",
      status: "CREATED"
    }
  }' > test-event.json
```

The timestamp is a fixed example value for the test event. It is not intended to represent the actual time the lab is executed.

### Step 2 — Inspect JSON

```bash
jq . test-event.json
```

### Step 3 — Test Faulty Pattern

```bash
aws events test-event-pattern \
  --event-pattern file://faulty-event-pattern.json \
  --event file://test-event.json \
  --region "$AWS_REGION" \
  > evidence/faulty-pattern-test.json
```

### Step 4 — Inspect Result

```bash
jq . evidence/faulty-pattern-test.json
```

Expected:

```json
{
  "Result": false
}
```

### Step 5 — Verify False Result

```bash
jq -e '.Result == false' \
  evidence/faulty-pattern-test.json
```

Expected:

```text
true
```

### Step 6 — Test Correct Pattern

```bash
aws events test-event-pattern \
  --event-pattern file://correct-event-pattern.json \
  --event file://test-event.json \
  --region "$AWS_REGION" \
  > evidence/correct-pattern-test.json
```

### Step 7 — Verify True Result

```bash
jq -e '.Result == true' \
  evidence/correct-pattern-test.json
```

Expected:

```text
true
```

### Step 8 — Compare Results

```bash
echo "Faulty pattern:"
jq '.Result' evidence/faulty-pattern-test.json

echo "Correct pattern:"
jq '.Result' evidence/correct-pattern-test.json
```

Expected:

```text
Faulty pattern:
false

Correct pattern:
true
```

### Test Comparison

| Test | Result |
|---|---|
| Same sample event | Used for both tests |
| Faulty `detail-type` | ordercreated |
| Correct `detail-type` | OrderCreated |
| Faulty pattern result | false |
| Correct pattern result | true |

### Investigation Conclusion

The case-sensitive mismatch is confirmed independently of the SQS target and the live rule's delivery state.

---

## 21. Investigate the Active AWS Configuration

### Step 1 — Retrieve Deployed Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-investigation.json
```

### Step 2 — Extract Deployed Pattern

```bash
jq -r '.EventPattern' \
  evidence/rule-investigation.json \
  > evidence/active-event-pattern.json
```

### Step 3 — Inspect Published DetailType

```bash
jq -r '.[0].DetailType' \
  fault-event.json
```

Expected:

```text
OrderCreated
```

### Step 4 — Inspect Rule Detail Type

```bash
jq -r '.["detail-type"][0]' \
  evidence/active-event-pattern.json
```

Expected:

```text
ordercreated
```

### Step 5 — Detect Mismatch Automatically

```bash
export PUBLISHED_TYPE=$(jq -r \
  '.[0].DetailType' \
  fault-event.json)

export EXPECTED_TYPE=$(jq -r \
  '.["detail-type"][0]' \
  evidence/active-event-pattern.json)

echo "Published: $PUBLISHED_TYPE"
echo "Expected:  $EXPECTED_TYPE"

if [[ "$PUBLISHED_TYPE" != "$EXPECTED_TYPE" ]]; then

  echo "ROOT CAUSE FOUND"
  echo "Case-sensitive detail-type mismatch."

fi
```

Expected:

```text
Published: OrderCreated
Expected:  ordercreated

ROOT CAUSE FOUND
Case-sensitive detail-type mismatch.
```

### Step 6 — Verify SQS Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-investigation.json
```

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-investigation.json | jq .
```

### Step 7 — Verify Rule State

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-investigation.json
```

Expected:

```text
true
```

### Investigation Findings

| Check | Finding |
|---|---|
| PutEvents | Successful |
| Event Bus | Exists |
| Rule State | ENABLED |
| SQS Target | Correct |
| SQS Policy | Correct |
| Published DetailType | OrderCreated |
| Deployed Detail Type | ordercreated |
| TestEventPattern | false |
| Root Cause | Event pattern mismatch |

---

## 22. Root Cause Analysis — Five Whys

### Primary Root Cause

The deployed EventBridge event pattern uses the incorrect capitalization for `detail-type`.

### Five Whys

**Why 1 — Why wasn't ORD-2002 delivered?**

The EventBridge rule did not match the event.

**Why 2 — Why didn't it match?**

The event pattern expected `ordercreated`, but the published event contained `OrderCreated`.

**Why 3 — Why did this difference cause failure?**

EventBridge exact string matching is case-sensitive.

**Why 4 — Why did PutEvents still succeed?**

Event publishing and rule matching are separate operations.

**Why 5 — How could the incident be prevented?**

Validate event contracts, use TestEventPattern during deployment, and verify end-to-end target delivery.

### Root Cause Diagram

```text
Event Pattern Modified
          |
          v
Wrong Detail Type
ordercreated
          |
          v
Application Publishes
OrderCreated
          |
          v
Exact Comparison Fails
          |
          v
EventBridge Rule Does Not Match
          |
          v
No Target Invocation
          |
          v
Order Event Missing from SQS
```

### Root Cause Classification

| Category | Finding |
|---|---|
| Service | Amazon EventBridge |
| Failure Type | Incorrect event pattern |
| Faulty Field | detail-type |
| Incorrect Value | ordercreated |
| Correct Value | OrderCreated |
| Rule State | ENABLED |
| Target Configuration | Correct |
| Target Authorization | Correct |
| Remediation | Restore original event pattern |

---

## 23. Remediation — Restore Correct Event Pattern

### Step 1 — Restore Correct Rule Configuration

```bash
aws events put-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --event-pattern file://correct-event-pattern.json \
  --state ENABLED \
  --description "Lab 02 match order creation events" \
  --region "$AWS_REGION" \
  > evidence/rule-remediated.json
```

### Step 2 — Retrieve Corrected Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-after-remediation.json
```

### Step 3 — Verify Rule Is Enabled

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-after-remediation.json
```

Expected:

```text
true
```

### Step 4 — Verify Correct Pattern

```bash
jq -r '.EventPattern' \
  evidence/rule-after-remediation.json |
jq -e '
  .source == ["com.lab02.orders"]
  and .["detail-type"] == ["OrderCreated"]
  and .detail.status == ["CREATED"]
'
```

Expected:

```text
true
```

### Step 5 — Save Deployed Pattern

```bash
jq -r '.EventPattern' \
  evidence/rule-after-remediation.json \
  > evidence/deployed-correct-pattern.json
```

### Step 6 — Test Deployed Pattern

```bash
aws events test-event-pattern \
  --event-pattern file://evidence/deployed-correct-pattern.json \
  --event file://test-event.json \
  --region "$AWS_REGION" \
  > evidence/remediation-pattern-test.json
```

### Step 7 — Verify Successful Matching

```bash
jq -e '.Result == true' \
  evidence/remediation-pattern-test.json
```

Expected:

```text
true
```

### Remediation Finding

The rule remains enabled, its SQS target remains attached, and the original event pattern has been restored.

Allow the update to propagate before performing the recovery delivery test.

---

## 24. Recovery Verification — ORD-2003

### Step 1 — Create Recovery Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab02.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-2003",
      status: "CREATED"
    } | tojson),
    EventBusName: $bus
  }]' > recovery-event.json
```

### Step 2 — Publish Event

```bash
aws events put-events \
  --entries file://recovery-event.json \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 3 — Verify PutEvents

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

### Step 4 — Receive from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/recovery-receive.json
```

Repeat if necessary.

### Step 5 — Verify ORD-2003

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .detail.order_id == "ORD-2003"
        and .["detail-type"] == "OrderCreated"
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

### Step 7 — Verify EventId Correlation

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

if [[ -n "$RECOVERY_RECEIPT" ]]; then

  aws sqs delete-message \
    --queue-url "$QUEUE_URL" \
    --receipt-handle "$RECOVERY_RECEIPT" \
    --region "$AWS_REGION"

else

  echo "Recovery event not verified. Investigate before cleanup."

fi
```

### Before-and-After Comparison

| Check | Baseline | Fault | Recovery |
|---|---|---|---|
| Event Bus | Healthy | Healthy | Healthy |
| Rule State | ENABLED | ENABLED | ENABLED |
| Pattern Detail Type | OrderCreated | ordercreated | OrderCreated |
| SQS Target | Attached | Attached | Attached |
| Queue Policy | Correct | Correct | Correct |
| PutEvents | Successful | Successful | Successful |
| Pattern Match | Yes | No | Yes |
| Test Event | ORD-2001 | ORD-2002 | ORD-2003 |
| SQS Receipt | Verified | Not observed | Verified |

### Recovery Consideration

Restoring the event pattern does not automatically replay ORD-2002.

Missed events require an existing EventBridge archive or another durable recovery mechanism if they must be processed later.

For critical systems, use event retention and idempotent reprocessing strategies.

---

## 25. CloudWatch Metrics Investigation

### Relevant Metrics

| Metric | Purpose |
|---|---|
| TriggeredRules | Rule trigger activity |
| MatchedEvents | Matching event activity |
| Invocations | Target invocation activity |
| FailedInvocations | Failed target invocations |

### Important Custom Event Bus Detail

For the classic EventBridge rule metrics used in this lab, query both:

```text
EventBusName = eb-lab02-order-bus

RuleName = eb-lab02-order-rule
```

Using only the RuleName dimension can retrieve a different metric series associated with the default event bus.

### Step 1 — Define Time Window

```bash
export START_TIME=$(date -u -d '60 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 2 — Query TriggeredRules

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Events \
  --metric-name TriggeredRules \
  --dimensions \
    Name=EventBusName,Value="$BUS_NAME" \
    Name=RuleName,Value="$RULE_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/triggered-rules.json
```

### Step 3 — Query Invocations

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Events \
  --metric-name Invocations \
  --dimensions \
    Name=EventBusName,Value="$BUS_NAME" \
    Name=RuleName,Value="$RULE_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/invocations.json
```

### Step 4 — Query FailedInvocations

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
  > evidence/failed-invocations.json
```

### Step 5 — Inspect Metrics

```bash
jq . evidence/triggered-rules.json
jq . evidence/invocations.json
jq . evidence/failed-invocations.json
```

### Production Interpretation

A mismatched event pattern prevents the rule from selecting an event for target delivery.

This is different from a target invocation failure.

The FailedInvocations metric does not necessarily increase when a rule simply does not match an event.

CloudWatch metrics may arrive with a delay. The monitoring window can also include baseline and recovery activity.

Use metric timestamps and configuration evidence rather than interpreting totals alone.

---

## 26. Cloud Security Engineering Considerations

### Least Privilege

Restrict who can create, modify, or delete EventBridge rules.

### Event Contract Validation

Standardize event source names, detail types, and JSON property names.

### Change Control

Review event pattern changes before deployment.

### Automated Pattern Testing

Include TestEventPattern checks in CI/CD pipelines.

### Monitoring

Monitor unexpected drops in matched events and target invocation activity.

### SQS Authorization

Keep resource policies restricted to the intended EventBridge rule ARN.

### Security Alert Routing

Incorrect patterns can prevent security events from reaching monitoring or remediation systems.

### Event Recovery

Use appropriate archive or durable event-recovery mechanisms when important events must not be lost.

### Idempotency

Ensure downstream consumers can safely process duplicate or replayed events.

### Security Principle

**An EventBridge rule can be enabled and correctly authorized but still fail to route an event because its event pattern doesn't match.**

---

## 27. Cost Management and Production Prevention

### AWS Cost Considerations

| Resource | Cost Consideration |
|---|---|
| Custom EventBridge Bus | Custom event ingestion usage |
| EventBridge Rule | Applicable event-processing usage |
| SQS Queue | API requests |
| CloudWatch | Monitoring usage |
| IAM | No separate standard IAM charge |

### Cost Controls

- Use small test events.
- Avoid repeated unnecessary publishing.
- Keep the queue empty after verification.
- Delete unused rules and targets.
- Delete the custom event bus after testing.
- Avoid unnecessary compute resources.

### Production Prevention

**Infrastructure as Code:** Manage event patterns using Terraform or CloudFormation.

**Automated Testing:** Use TestEventPattern to validate known matching and nonmatching events.

**Schema Consistency:** Standardize event names and JSON field structures.

**Deployment Verification:** Publish a controlled test event and verify actual target receipt.

**Monitoring:** Detect unexpected changes in matching and delivery activity.

### Production Troubleshooting Decision Tree

```text
EventBridge Notification Missing
               |
               v
         Verify PutEvents
               |
               v
          Check Event Bus
               |
               v
          Describe Rule
               |
               v
          Rule ENABLED?
           /        \
         No          Yes
         |            |
         v            v
     Enable Rule   Inspect Pattern
                      |
                      v
                TestEventPattern
                      |
                +-----+-----+
                |           |
              false        true
                |           |
                v           v
          Fix Pattern   Check Target
                |           |
                |           v
                |      Check Permissions
                |           |
                +-----+-----+
                      |
                      v
                Publish New Event
                      |
                      v
                Verify SQS Receipt
```

---

## 28. Save Environment and Cleanup

### Step 1 — Save Resource Variables

```bash
cat > lab02-resources.env <<EOF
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
export TARGET_ID="$TARGET_ID"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab02-resources.env
```

### Step 2 — Restore Variables Later

```bash
source lab02-resources.env
```

### Step 3 — Verify Event Bus Ownership

```bash
aws events list-tags-for-resource \
  --resource-arn "$BUS_ARN" \
  --region "$AWS_REGION"
```

### Step 4 — Verify SQS Queue Ownership

```bash
aws sqs list-queue-tags \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

Confirm both resources belong to:

```text
EventBridge-Troubleshooting-Lab02
```

### Step 5 — Verify Final Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/final-rule.json
```

### Step 6 — Verify Correct Detail Type

```bash
jq -r '.EventPattern' \
  evidence/final-rule.json |
jq -e '.["detail-type"] == ["OrderCreated"]'
```

Expected:

```text
true
```

### Step 7 — Remove Rule Target

```bash
aws events remove-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --ids "$TARGET_ID" \
  --region "$AWS_REGION" \
  > evidence/targets-removed.json
```

### Step 8 — Verify Target Removal

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/targets-removed.json
```

Expected:

```text
true
```

### Step 9 — Delete Rule

```bash
aws events delete-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Step 10 — Delete Event Bus

```bash
aws events delete-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Step 11 — Delete SQS Queue

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Step 12 — Verify Deletion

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

Expected: resource-not-found responses after deletion propagates.

### Cleanup Summary

| Resource | Expected Final State |
|---|---|
| EventBridge Event Bus | Deleted |
| EventBridge Rule | Deleted |
| SQS Target Association | Removed |
| SQS Queue | Deleted |
| Queue Policy | Removed with queue |
| IAM Roles | None created |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-EB-002 |
| AWS Services | EventBridge, SQS |
| Region | us-east-1 |
| Event Bus | eb-lab02-order-bus |
| Rule | eb-lab02-order-rule |
| Target | eb-lab02-order-queue |
| Failure Type | Event pattern mismatch |
| Faulty Detail Type | ordercreated |
| Correct Detail Type | OrderCreated |
| Baseline Event | ORD-2001 |
| Fault Event | ORD-2002 |
| Recovery Event | ORD-2003 |
| Root Cause | Case-sensitive string mismatch |
| Remediation | Restore correct pattern |
| Verification | TestEventPattern and SQS receipt |
| Incident Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured WSL2 and AWS CLI |
| Event Bus | Created custom bus |
| Queue | Created SQS target |
| Rule | Created correct enabled rule |
| Authorization | Configured queue policy |
| Target | Attached SQS |
| Baseline | Delivered ORD-2001 |
| Fault Injection | Changed detail-type capitalization |
| Detection | ORD-2002 not received |
| Investigation | Inspected active pattern |
| Pattern Testing | False for faulty pattern |
| Comparison | True for correct pattern |
| Root Cause | Case-sensitive mismatch |
| Remediation | Restored correct pattern |
| Recovery | Delivered ORD-2003 |
| Monitoring | Reviewed CloudWatch metrics |
| Cleanup | Removed temporary resources |

This represents a simulated incident workflow, not measured production timestamps.

### Interview Questions and Answers

**Q1. What is an EventBridge event pattern?**

A JSON document defining which events an EventBridge rule should match.

**Q2. What is the difference between source and detail-type?**

Source identifies the event producer. Detail type identifies the event category.

**Q3. Are EventBridge exact string comparisons case-sensitive?**

Yes.

**Q4. Why might PutEvents succeed while the rule doesn't match?**

Publishing and pattern evaluation are separate operations.

**Q5. What is TestEventPattern?**

An API that checks whether a sample event matches a JSON event pattern.

**Q6. Does TestEventPattern verify SQS delivery?**

No.

**Q7. How do you inspect the deployed rule pattern?**

Use `aws events describe-rule`.

**Q8. How do you modify a rule pattern?**

Use `aws events put-rule` with the corrected event pattern.

**Q9. Can an enabled rule fail to match events?**

Yes. The pattern may be incorrect.

**Q10. What happens if one required nested field doesn't match?**

The event does not satisfy the complete pattern.

**Q11. Why did ORD-2002 fail to match?**

Its detail type was `OrderCreated`, but the rule expected `ordercreated`.

**Q12. What is the difference between pattern mismatch and target invocation failure?**

A pattern mismatch prevents selection of the event. A target invocation failure occurs after the rule matches and attempts delivery.

**Q13. Why might FailedInvocations remain zero?**

Because the mismatched rule never attempted target invocation for that event.

**Q14. How do you validate patterns before deployment?**

Use TestEventPattern with known matching and nonmatching sample events.

**Q15. Can EventBridge match strings without considering case?**

Yes, when an appropriate supported comparison operator such as `equals-ignore-case` is used intentionally.

**Q16. Why should event producers follow consistent schemas?**

To avoid routing errors and integration failures.

**Q17. Can an incorrect pattern affect security monitoring?**

Yes. It may exclude important security events from downstream detection or automation.

**Q18. Does correcting a pattern automatically replay missed events?**

No.

**Q19. What prevents unexpected sources from sending to the SQS target under the lab policy?**

The queue policy restricts delivery using the EventBridge rule ARN.

**Q20. How would you explain this lab in an interview?**

I created a custom EventBridge bus, configured an enabled rule, and attached an SQS queue as its target.

I applied the required SQS resource policy and verified healthy event delivery.

Next, I deliberately changed the event pattern's detail-type from OrderCreated to ordercreated while keeping the rule enabled and all target permissions correct.

The event bus continued accepting events, but the rule no longer matched them.

I investigated the deployed pattern and used TestEventPattern to compare the faulty and correct configurations.

The faulty pattern returned false, while the correct pattern returned true for the same event.

I identified the case-sensitive mismatch as the root cause, restored the correct pattern, and verified successful delivery of a new event to SQS.

This demonstrated AWS event-routing troubleshooting, pattern validation, root cause analysis, and production-style remediation.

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
│   ├── README.md
│   ├── .gitignore
│   ├── correct-event-pattern.json
│   ├── faulty-event-pattern.json
│   ├── targets.json
│   ├── baseline-event.json
│   ├── fault-event.json
│   ├── recovery-event.json
│   ├── test-event.json
│   ├── sqs-queue-policy.json
│   ├── queue-attributes.json
│   ├── lab02-resources.env
│   │
│   └── evidence/
│       ├── bus-created.json
│       ├── bus-baseline.json
│       ├── queue-created.json
│       ├── queue-baseline.json
│       ├── rule-created.json
│       ├── rule-baseline.json
│       ├── queue-policy-baseline.json
│       ├── targets-created.json
│       ├── targets-baseline.json
│       ├── baseline-publish.json
│       ├── baseline-receive.json
│       ├── rule-before-fault.json
│       ├── fault-rule-update.json
│       ├── rule-after-fault.json
│       ├── targets-during-fault.json
│       ├── fault-start.txt
│       ├── fault-publish.json
│       ├── fault-receive.json
│       ├── faulty-pattern-test.json
│       ├── correct-pattern-test.json
│       ├── rule-investigation.json
│       ├── active-event-pattern.json
│       ├── queue-policy-investigation.json
│       ├── rule-remediated.json
│       ├── rule-after-remediation.json
│       ├── deployed-correct-pattern.json
│       ├── remediation-pattern-test.json
│       ├── recovery-publish.json
│       ├── recovery-receive.json
│       ├── triggered-rules.json
│       ├── invocations.json
│       ├── failed-invocations.json
│       ├── final-rule.json
│       └── targets-removed.json
│
├── 03-target-invocation-failure/
├── 04-eventbridge-schedule-failure/
├── 05-eventbridge-to-lambda-permission-error/
├── 06-eventbridge-to-sqs-failure/
├── 07-dead-letter-queue-configuration/
├── 08-event-archive-and-replay-troubleshooting/
├── 09-eventbridge-cross-account-event-failure/
└── 10-eventbridge-pipes-processing-failure/
```

### Recommended Public GitHub Structure

```text
02-incorrect-event-pattern/
├── README.md
├── .gitignore
├── correct-event-pattern.json
├── faulty-event-pattern.json
├── targets.json
├── baseline-event.json
├── fault-event.json
├── recovery-event.json
└── test-event.json
```

Generated AWS policies, private evidence, and account-specific environment variables are excluded from Git by default.

The commands required to recreate these resources are documented in this README.

### Recommended `.gitignore`

```gitignore
# Private AWS investigation evidence
evidence/

# Generated AWS resource policies
sqs-queue-policy.json
queue-attributes.json

# Local environment
lab02-resources.env
.env
.env.*

# Logs and credentials
*.log
*.pem
*.key

# Python
__pycache__/
*.pyc
.venv/
```

### Skills Demonstrated

- Amazon EventBridge.
- Custom event buses.
- EventBridge rules.
- Event patterns.
- Nested event matching.
- Exact string comparisons.
- Case-sensitive matching.
- EventBridge TestEventPattern.
- EventBridge PutEvents.
- EventBridge PutRule.
- EventBridge DescribeRule.
- EventBridge PutTargets.
- Amazon SQS targets.
- SQS resource policies.
- `events.amazonaws.com`.
- `sqs:SendMessage`.
- `aws:SourceArn`.
- EventId correlation.
- AWS CLI v2.
- WSL2 Ubuntu.
- Bash.
- jq.
- CloudWatch monitoring.
- Controlled fault injection.
- Event-routing troubleshooting.
- Root cause analysis.
- Production remediation.
- Cloud security engineering.
- Resource cleanup.

### Lessons Learned

This lab demonstrates how an incorrect EventBridge event pattern can prevent legitimate events from reaching their destination even when infrastructure and permissions are healthy.

We created a custom EventBridge bus and configured an enabled rule that matched order-created events.

We attached an SQS queue as the target and applied the required resource policy.

We verified successful delivery of ORD-2001.

Next, we deliberately changed the event pattern from `OrderCreated` to `ordercreated`.

The event bus continued accepting events, but the rule stopped matching the intended event type.

We used TestEventPattern to prove that the faulty pattern returned false and the correct pattern returned true.

We identified the capitalization mismatch as the root cause.

After restoring the correct pattern, we verified delivery of ORD-2003.

Finally, we reviewed CloudWatch metrics, production prevention, security controls, and resource cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-EB-002 |
| Scenario | Incorrect Event Pattern |
| Event Bus | eb-lab02-order-bus |
| EventBridge Rule | eb-lab02-order-rule |
| SQS Target | eb-lab02-order-queue |
| Region | us-east-1 |
| Baseline Event | ORD-2001 |
| Baseline Delivery | Successful |
| Fault Injection | Incorrect detail-type |
| Faulty Value | ordercreated |
| Correct Value | OrderCreated |
| Fault Event | ORD-2002 |
| Fault Observation | No matching delivery |
| Faulty Pattern Test | false |
| Correct Pattern Test | true |
| Root Cause | Case-sensitive mismatch |
| Remediation | Restore correct pattern |
| Recovery Event | ORD-2003 |
| Recovery Delivery | Verified |
| Monitoring | Investigated |
| Security Review | Covered |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon EventBridge event patterns determine which events reach downstream AWS services.

A rule can remain enabled and correctly configured with a target while still failing to process events because its pattern does not match the published event structure.

Cloud Engineers and Cloud Security Engineers must understand exact string matching, nested JSON conditions, event schemas, and TestEventPattern.

This lab demonstrates how to reproduce a case-sensitive pattern mismatch, investigate the active rule, identify the root cause, restore the correct pattern, and verify successful event delivery.

**Key Takeaway:** A successful PutEvents response and an enabled EventBridge rule do not guarantee that an event matches the rule. Always verify the deployed pattern and test it against the actual event structure.

---

## Official AWS Documentation

- [Amazon EventBridge User Guide](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-what-is.html)
- [EventBridge Event Patterns](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-event-patterns.html)
- [Event Pattern Syntax](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-create-pattern.html)
- [Event Pattern Comparison Operators](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-create-pattern-operators.html)
- [Event Pattern Best Practices](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-patterns-best-practices.html)
- [Troubleshooting EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-troubleshooting.html)
- [Monitoring EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-monitoring.html)
- [EventBridge Resource-Based Policies](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-use-resource-based.html)
- [AWS CLI — TestEventPattern](https://docs.aws.amazon.com/cli/latest/reference/events/test-event-pattern.html)
- [AWS CLI — PutRule](https://docs.aws.amazon.com/cli/latest/reference/events/put-rule.html)
- [AWS CLI — DescribeRule](https://docs.aws.amazon.com/cli/latest/reference/events/describe-rule.html)
- [AWS CLI — PutEvents](https://docs.aws.amazon.com/cli/latest/reference/events/put-events.html)
- [Amazon EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)