# Lab 01 — Amazon EventBridge Rule Not Triggering

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to troubleshoot an Amazon EventBridge rule that fails to trigger because it has been accidentally disabled.

Amazon EventBridge is a serverless event-routing service used to connect applications, AWS services, and event-driven workloads.

Cloud Engineers commonly use EventBridge for application integration, infrastructure automation, security monitoring, operational workflows, and distributed systems.

However, publishing an event successfully does not guarantee that an EventBridge rule will match the event or deliver it to a target.

In production, an EventBridge rule may fail to trigger because of:

- Disabled rule state.
- Incorrect event pattern.
- Wrong event bus.
- Missing target configuration.
- Incorrect target permissions.
- Rule configuration changes.
- EventBridge configuration propagation delays.

In this lab, we create a custom EventBridge event bus, configure an enabled rule, and connect it to an Amazon SQS queue.

We establish a healthy baseline by publishing an order-created event and verifying that the queue receives it.

Next, we deliberately disable the rule while keeping the event bus, event pattern, SQS target, and permissions unchanged.

The application continues publishing events successfully, but the disabled rule no longer routes them to SQS after the state change propagates.

We investigate the event bus, rule state, event pattern, target configuration, queue policy, and CloudWatch metrics.

After identifying the root cause, we enable the rule and verify successful delivery of another event.

Finally, we review production prevention strategies, security controls, cost considerations, and resource cleanup.

### Primary Learning Outcome

**A successful EventBridge PutEvents response does not guarantee event routing. A disabled rule does not match incoming events once its state change takes effect.**

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-EB-001 |
| Lab Name | EventBridge Rule Not Triggering |
| Difficulty | Beginner–Intermediate |
| Primary AWS Service | Amazon EventBridge |
| Destination Service | Amazon SQS |
| Monitoring | Amazon CloudWatch |
| Supporting Service | AWS IAM |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| Event Bus | `eb-lab01-order-bus` |
| EventBridge Rule | `eb-lab01-order-rule` |
| SQS Queue | `eb-lab01-order-queue` |
| Target ID | `OrderQueueTarget` |
| Event Source | `com.lab01.orders` |
| Event Detail Type | `OrderCreated` |
| Fault Injection | Disable EventBridge rule |
| Baseline Event | ORD-1001 |
| Fault Event | ORD-1002 |
| Recovery Event | ORD-1003 |
| Root Cause | Rule state DISABLED |
| Remediation | Enable EventBridge rule |
| Verification | Event received by SQS |
| Project Tag | EventBridge-Troubleshooting-Lab01 |
| Cleanup | Delete rule, bus, target, and queue |

### Incident Classification

**Category:** Event-Driven Application Integration Failure

**Affected Component:** EventBridge Rule

**Failure Type:** Disabled Rule Configuration

**Business Impact:** Order events are published successfully but are not routed to the subscribed SQS queue.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon EventBridge architecture.
2. Custom EventBridge event buses.
3. EventBridge rules.
4. Event patterns.
5. EventBridge target configuration.
6. Amazon SQS as an EventBridge target.
7. EventBridge PutEvents API.
8. EventBridge PutRule API.
9. EventBridge PutTargets API.
10. Enabled and disabled rule states.
11. EventBridge DisableRule API.
12. EventBridge EnableRule API.
13. EventBridge DescribeRule API.
14. EventBridge TestEventPattern API.
15. SQS resource-based policies.
16. EventBridge service principals.
17. `sqs:SendMessage`.
18. `aws:SourceArn`.
19. EventId correlation.
20. CloudWatch EventBridge metrics.
21. Controlled fault injection.
22. AWS CLI troubleshooting.
23. Linux Bash.
24. jq JSON processing.
25. Root cause analysis.
26. Production remediation.
27. Event routing verification.
28. Cloud security considerations.
29. Cost management.
30. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce application publishes order events to an EventBridge event bus.

The order-processing service uses an SQS queue as the destination for order-created events.

The EventBridge rule matches application events and sends them to the queue.

### Expected Behavior

When the application publishes:

```json
{
  "order_id": "ORD-1001",
  "status": "CREATED"
}
```

with the EventBridge source `com.lab01.orders` and detail type `OrderCreated`, the rule should match and send the event to SQS.

### Production Incident

During an infrastructure deployment, the EventBridge rule is accidentally disabled.

The event bus continues accepting publications.

The event pattern remains correct.

The SQS target remains attached.

The queue resource policy remains correct.

However, EventBridge stops matching events against the disabled rule after the change takes effect.

### Symptoms

- PutEvents succeeds.
- PutEvents returns an EventId.
- Event bus exists.
- Rule exists.
- Event pattern is correct.
- SQS target is attached.
- SQS permissions are valid.
- Rule state is DISABLED.
- Expected order events are not received.

### Potential Business Impact

- Unprocessed orders.
- Delayed fulfillment.
- Missing application events.
- Interrupted microservice communication.
- Delayed operational automation.
- Reduced event-processing reliability.

### Incident Objective

Identify the disabled rule, restore its enabled state, and verify that new events are delivered to the SQS queue.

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
                    Pattern Matches
                          |
                          v
                       SQS Target
                          |
                          v
                    SQS Queue Policy
                          |
                          v
                    Message Received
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
                     State: DISABLED
                          |
                          X
                     Rule Matching
                          |
                          X
                       SQS Target
                          |
                          v
                    No New Message
```

### Recovery Architecture

```text
                    EventBridge Bus
                          |
                          v
                   EventBridge Rule
                     State: ENABLED
                          |
                          v
                     Event Matches
                          |
                          v
                       SQS Queue
                          |
                          v
                    ORD-1003 Received
```

### AWS Components

| Component | Purpose |
|---|---|
| Custom Event Bus | Receives application events |
| EventBridge Rule | Matches events |
| Event Pattern | Defines matching conditions |
| EventBridge Target | Specifies destination |
| SQS Queue | Receives matching events |
| SQS Queue Policy | Authorizes EventBridge delivery |
| AWS IAM | Controls management operations |
| AWS STS | Identifies the AWS caller |
| CloudWatch | Provides rule and invocation metrics |
| AWS CLI | Creates and investigates resources |
| Bash | Executes troubleshooting commands |
| jq | Processes JSON configuration |

---

## 05. Understanding EventBridge Event Buses

An EventBridge event bus receives events from applications or AWS services.

### Architecture

```text
Application
     |
     v
PutEvents
     |
     v
EventBridge Event Bus
     |
     v
Rules
     |
     v
Targets
```

### Event Bus Types

Amazon EventBridge supports AWS-managed default event buses, custom event buses, and partner event buses.

For this lab, we use a dedicated custom event bus.

### Why Use a Custom Event Bus?

- Separates application events.
- Supports independent rules.
- Simplifies testing.
- Provides a dedicated event-routing environment.
- Avoids modifying default-bus workloads.

### Lab Event Bus

```text
eb-lab01-order-bus
```

---

## 06. Understanding EventBridge Rules

An EventBridge rule evaluates incoming events using an event pattern or runs on a schedule where supported.

For this lab, we use an event-pattern-based rule.

### Rule Architecture

```text
Incoming Event
       |
       v
Event Pattern
       |
   +---+---+
   |       |
 Match   No Match
   |       |
   v       v
 Target  No Routing
```

### Rule States

| State | Meaning |
|---|---|
| ENABLED | Rule can match incoming events |
| DISABLED | Rule does not match incoming events after the state change takes effect |

### Important Behavior

A rule may exist and contain a valid event pattern while still being disabled.

A successful event publication does not automatically enable rules.

---

## 07. Understanding Event Patterns

An EventBridge event pattern is a JSON document defining which events the rule should match.

### Lab Pattern

```json
{
  "source": ["com.lab01.orders"],
  "detail-type": ["OrderCreated"]
}
```

### Field Explanation

| Field | Meaning |
|---|---|
| source | Identifies the event producer |
| detail-type | Identifies the event category |
| detail | Contains event-specific data |

### Matching Event

```json
{
  "source": "com.lab01.orders",
  "detail-type": "OrderCreated",
  "detail": {
    "order_id": "ORD-1001",
    "status": "CREATED"
  }
}
```

### Nonmatching Event

```json
{
  "source": "com.lab01.payments",
  "detail-type": "PaymentCompleted",
  "detail": {
    "payment_id": "PAY-1001"
  }
}
```

### Important Distinction

An event pattern can be correct while the rule remains disabled.

This is the main troubleshooting concept of Lab 01.

---

## 08. Understanding EventBridge to SQS Permissions

EventBridge requires authorization to send messages to an SQS target.

For the standard same-account SQS target used here, the queue resource-based policy grants the EventBridge service permission to call `sqs:SendMessage`.

### Required Permission

```text
Principal = events.amazonaws.com

Action = sqs:SendMessage

Resource = SQS Queue ARN

SourceArn = EventBridge Rule ARN
```

### Why Use SourceArn?

The `aws:SourceArn` condition restricts which EventBridge rule can send messages through the permission statement.

### Security Principle

Do not grant unrestricted SQS sending permissions when a specific source rule can be authorized.

---

## 09. Prerequisites and Safety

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
events:PutTargets
events:ListTargetsByRule
events:RemoveTargets
events:DisableRule
events:EnableRule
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

These are relevant AWS actions, not a complete IAM policy.

### Safety Requirements

- Use a dedicated custom event bus.
- Use a dedicated SQS queue.
- Do not disable production rules.
- Verify AWS account and Region.
- Save configuration evidence.
- Use fabricated order events.
- Apply least-privilege queue permissions.
- Keep account-specific evidence private.
- Clean up temporary resources.

### Project Tag

```text
Project = EventBridge-Troubleshooting-Lab01
```

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-eventbridge-troubleshooting-labs

mkdir -p 01-eventbridge-rule-not-triggering

cd 01-eventbridge-rule-not-triggering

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

export BUS_NAME="eb-lab01-order-bus"
export RULE_NAME="eb-lab01-order-rule"
export QUEUE_NAME="eb-lab01-order-queue"

export TARGET_ID="OrderQueueTarget"

export PROJECT_TAG="EventBridge-Troubleshooting-Lab01"

export BUS_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:event-bus/${BUS_NAME}"

export RULE_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:rule/${BUS_NAME}/${RULE_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"
```

### Step 5 — Verify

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
# AWS investigation evidence
evidence/

# Account-specific policies
sqs-queue-policy.json
queue-attributes.json

# Local configuration
lab01-resources.env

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
EOF
```

---

## 11. Verify Existing Resources

Before creating AWS resources, verify that the intended names are available.

### Check Event Bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Check SQS Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

### Expected Findings

For a new lab, both should return resource-not-found errors.

If resources already exist, verify ownership rather than overwriting them.

---

## 12. Create Custom EventBridge Bus

### Step 1 — Create Event Bus

```bash
aws events create-event-bus \
  --name "$BUS_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/event-bus-created.json
```

### Step 2 — Inspect Response

```bash
jq . evidence/event-bus-created.json
```

### Step 3 — Describe Event Bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/event-bus-baseline.json
```

### Step 4 — Validate ARN

```bash
jq -e \
  --arg arn "$BUS_ARN" \
  '.Arn == $arn' \
  evidence/event-bus-baseline.json
```

Expected:

```text
true
```

### Expected Result

The custom EventBridge bus exists and is ready to accept application events.

---

## 13. Create the SQS Target Queue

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

### Step 4 — Inspect

```bash
jq . evidence/queue-baseline.json
```

### Expected Result

A dedicated Standard SQS queue is available as the EventBridge target.

---

## 14. Create the EventBridge Rule

### Step 1 — Create Event Pattern

Create `event-pattern.json`:

```bash
cat > event-pattern.json <<'EOF'
{
  "source": ["com.lab01.orders"],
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
  --description "Lab 01 route order created events to SQS" \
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

### Step 5 — Verify Enabled State

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-baseline.json
```

Expected:

```text
true
```

### Step 6 — Inspect Rule Configuration

```bash
jq '{
  Name,
  Arn,
  EventBusName,
  State,
  EventPattern
}' evidence/rule-baseline.json
```

### Expected Result

The rule exists on the custom event bus and is enabled.

---

## 15. Configure SQS Resource Policy

### Step 1 — Generate Queue Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowEventBridgeLab01Delivery",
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

### Step 5 — Save Applied Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-baseline.json
```

### Step 6 — Validate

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

The SQS queue authorizes the specific EventBridge rule to send messages.

---

## 16. Attach SQS Target to EventBridge Rule

### Step 1 — Generate Target Configuration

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

### Step 5 — Validate Target

```bash
jq -e \
  --arg id "$TARGET_ID" \
  --arg arn "$QUEUE_ARN" '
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
Matching Event Pattern
       |
       v
Configured SQS Target
       |
       v
Authorized SQS Queue
```

---

## 17. Establish Healthy Baseline — ORD-1001

### Step 1 — Generate Event

```bash
cat > baseline-event.json <<EOF
[
  {
    "Source": "com.lab01.orders",
    "DetailType": "OrderCreated",
    "Detail": "{\"order_id\":\"ORD-1001\",\"status\":\"CREATED\"}",
    "EventBusName": "$BUS_NAME"
  }
]
EOF
```

### Step 2 — Publish Baseline Event

```bash
aws events put-events \
  --entries file://baseline-event.json \
  --region "$AWS_REGION" \
  > evidence/baseline-publish.json
```

### Step 3 — Inspect Response

```bash
jq . evidence/baseline-publish.json
```

### Step 4 — Verify Publication

```bash
jq -e '
  .FailedEntryCount == 0
  and (.Entries | length) == 1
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

Repeat if the event has not arrived immediately.

### Step 6 — Inspect Event Body

```bash
jq '.Messages[]?.Body | fromjson' \
  evidence/baseline-receive.json
```

### Step 7 — Verify ORD-1001

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .source == "com.lab01.orders"
        and .["detail-type"] == "OrderCreated"
        and .detail.order_id == "ORD-1001"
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
  echo "Baseline message not verified."
fi
```

### Baseline Findings

| Component | Expected Result |
|---|---|
| Event Bus | Available |
| Rule | ENABLED |
| Event Pattern | Correct |
| SQS Target | Attached |
| Queue Policy | Correct |
| PutEvents | Successful |
| ORD-1001 | Delivered |
| EventId Correlation | Verified |

**Do not inject the fault until the healthy baseline succeeds.**

---

## 18. Fault Injection — Disable EventBridge Rule

### Objective

Disable the rule without changing its event pattern, event bus, target, or SQS policy.

### Step 1 — Save Current Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-before-fault.json
```

### Step 2 — Disable Rule

```bash
aws events disable-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Fault State

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-after-fault.json
```

### Step 4 — Verify DISABLED State

```bash
jq -e '.State == "DISABLED"' \
  evidence/rule-after-fault.json
```

Expected:

```text
true
```

### Step 5 — Verify Target Is Still Attached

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

### Step 6 — Verify Pattern Is Unchanged

```bash
jq -r '.EventPattern' \
  evidence/rule-after-fault.json | jq .
```

Expected:

```json
{
  "source": ["com.lab01.orders"],
  "detail-type": ["OrderCreated"]
}
```

### Fault Architecture

```text
Event Bus: Healthy
       |
       v
Rule: DISABLED
       |
       X
Event Matching
       |
       X
SQS Target
```

### Propagation Note

AWS documents that events may briefly continue matching a recently disabled rule.

Allow the state change to propagate before treating a delivery result as evidence of the settled fault condition.

---

## 19. Reproduce Incident — ORD-1002

### Step 1 — Record Fault Time

```bash
export FAULT_TIME=$(date -u '+%Y-%m-%dT%H:%M:%SZ')

printf '%s\n' "$FAULT_TIME" \
  > evidence/fault-start.txt
```

### Step 2 — Create Fault Event

```bash
cat > fault-event.json <<EOF
[
  {
    "Source": "com.lab01.orders",
    "DetailType": "OrderCreated",
    "Detail": "{\"order_id\":\"ORD-1002\",\"status\":\"CREATED\"}",
    "EventBusName": "$BUS_NAME"
  }
]
EOF
```

### Step 3 — Publish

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

A possible empty response:

```json
{}
```

### Step 7 — Verify ORD-1002 Not Observed

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson?
    | select(.detail.order_id == "ORD-1002")
  ]
  | length == 0
' evidence/fault-receive.json
```

Expected after disable-state propagation:

```text
true
```

### Step 8 — Inspect Queue Counts

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names \
    ApproximateNumberOfMessages \
    ApproximateNumberOfMessagesNotVisible \
  --region "$AWS_REGION" \
  > evidence/queue-counts-during-fault.json
```

### Step 9 — Inspect

```bash
jq . evidence/queue-counts-during-fault.json
```

### Evidence Limitation

A single empty SQS response does not conclusively prove permanent event loss.

SQS counts are approximate.

The important evidence is the disabled rule state combined with successful event publication and the absence of the expected target delivery.

### Fault Findings

| Component | Expected Result |
|---|---|
| Event Bus | Exists |
| PutEvents | Successful |
| Event Pattern | Correct |
| SQS Target | Attached |
| Queue Policy | Correct |
| Rule State | DISABLED |
| ORD-1002 | Not observed |
| Root Cause | Disabled EventBridge rule |

---

## 20. Investigate the Root Cause

### Step 1 — Verify AWS Identity

```bash
aws sts get-caller-identity \
  > evidence/caller-identity.json
```

### Step 2 — Verify Event Bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/bus-during-fault.json
```

### Step 3 — Retrieve Rule

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-investigation.json
```

### Step 4 — Inspect Rule State

```bash
jq '{
  Name,
  Arn,
  EventBusName,
  State,
  EventPattern
}' evidence/rule-investigation.json
```

### Step 5 — Programmatically Detect Root Cause

```bash
RULE_STATE=$(jq -r '.State' \
  evidence/rule-investigation.json)

if [[ "$RULE_STATE" == "DISABLED" ]]; then
  echo "ROOT CAUSE FOUND"
  echo "EventBridge rule is disabled."
else
  echo "Rule state: $RULE_STATE"
  echo "Investigate event pattern and target."
fi
```

Expected:

```text
ROOT CAUSE FOUND
EventBridge rule is disabled.
```

### Step 6 — Verify Target

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/targets-investigation.json
```

### Step 7 — Inspect Target

```bash
jq '.Targets[] | {Id,Arn}' \
  evidence/targets-investigation.json
```

### Step 8 — Verify SQS Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-investigation.json
```

### Step 9 — Inspect Policy

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-investigation.json | jq .
```

### Investigation Findings

| Investigation | Result |
|---|---|
| AWS Identity | Valid |
| Event Bus | Available |
| PutEvents | Successful |
| Rule Exists | Yes |
| Rule State | DISABLED |
| Event Pattern | Correct |
| SQS Target | Attached |
| Queue Authorization | Correct |
| Root Cause | Rule disabled |

---

## 21. Validate Event Pattern Separately

### Objective

Prove that the event pattern matches the intended event even while the rule is disabled.

### Step 1 — Create Complete Test Event

```bash
jq -n \
  --arg account "$ACCOUNT_ID" \
  --arg region "$AWS_REGION" \
  '{
    version: "0",
    id: "11111111-2222-3333-4444-555555555555",
    "detail-type": "OrderCreated",
    source: "com.lab01.orders",
    account: $account,
    time: "2026-12-04T15:00:00Z",
    region: $region,
    resources: [],
    detail: {
      order_id: "ORD-1002",
      status: "CREATED"
    }
  }' > test-event.json
```

### Step 2 — Test Pattern

```bash
aws events test-event-pattern \
  --event-pattern file://event-pattern.json \
  --event file://test-event.json \
  --region "$AWS_REGION" \
  > evidence/pattern-test.json
```

### Step 3 — Inspect Result

```bash
jq . evidence/pattern-test.json
```

Expected:

```json
{
  "Result": true
}
```

### Interpretation

The event pattern is valid for the test event.

However, TestEventPattern does not validate rule state, target permissions, or end-to-end delivery.

### Investigation Conclusion

The rule's event pattern is not the cause of this incident.

The disabled state is the root cause.

---

## 22. Root Cause Analysis — Five Whys

### Primary Root Cause

The EventBridge rule was disabled, preventing it from matching and routing incoming order events after the state change propagated.

### Five Whys

**Why 1 — Why wasn't ORD-1002 delivered?**

The EventBridge rule did not route the event.

**Why 2 — Why didn't the rule route it?**

The rule was disabled.

**Why 3 — Why did PutEvents still succeed?**

Event publication and rule evaluation are separate operations.

**Why 4 — Why didn't the valid event pattern and queue policy help?**

A disabled rule does not match incoming events once the state change becomes effective.

**Why 5 — How could this be prevented?**

Protect rule-state changes, use infrastructure as code, monitor expected event activity, and verify end-to-end routing after deployments.

### Root Cause Diagram

```text
EventBridge Rule Disabled
           |
           v
New Order Event Published
           |
           v
Custom Event Bus Accepts Event
           |
           v
Disabled Rule Not Evaluated for Matching
           |
           v
Target Invocation Not Attempted
           |
           v
Order Event Not Delivered to SQS
```

### Root Cause Classification

| Category | Finding |
|---|---|
| Service | Amazon EventBridge |
| Failure Type | Rule configuration |
| Faulty Component | Rule state |
| Fault State | DISABLED |
| Event Pattern | Correct |
| Destination Permissions | Correct |
| PutEvents | Successful |
| Remediation | Enable rule |

---

## 23. CloudWatch Metrics Investigation

### Relevant Metrics

| Metric | Purpose |
|---|---|
| TriggeredRules | Rules triggered by matching events |
| MatchedEvents | Matching event activity |
| Invocations | Target invocation activity |
| FailedInvocations | Failed target invocations |

### Important Custom Bus Requirement

For this lab, use both the event bus and rule dimensions:

```text
EventBusName = eb-lab01-order-bus

RuleName = eb-lab01-order-rule
```

Metrics with only `RuleName` generally describe rules on the default event bus.

### Step 1 — Configure Monitoring Window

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

### Metric Interpretation

CloudWatch metrics are aggregated and may arrive with delays.

Because the lab includes baseline and recovery events, successful rule activity may appear in the same monitoring window.

Compare the timestamps with the recorded fault time.

A disabled rule does not attempt normal matching after the state change propagates.

Therefore, this incident may not increase FailedInvocations.

### Important Difference

```text
Disabled Rule
     |
     v
No Rule Matching
     |
     v
No Target Invocation Attempt
```

A target invocation failure is different:

```text
Enabled Rule
     |
     v
Matching Event
     |
     v
Target Invocation Attempt
     |
     X
Invocation Failure
```

We will investigate target invocation failures separately in Lab 03.

---

## 24. Remediation — Enable the Rule

### Step 1 — Enable EventBridge Rule

```bash
aws events enable-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Step 2 — Retrieve Updated Configuration

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-after-remediation.json
```

### Step 3 — Verify Enabled State

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-after-remediation.json
```

Expected:

```text
true
```

### Step 4 — Verify Target Remains Attached

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/targets-after-remediation.json
```

### Step 5 — Verify Target ARN

```bash
jq -e \
  --arg arn "$QUEUE_ARN" '
  [.Targets[] | select(.Arn == $arn)]
  | length == 1
' evidence/targets-after-remediation.json
```

Expected:

```text
true
```

### Propagation Consideration

A recently enabled rule may not immediately begin matching incoming events.

Allow the state change to become effective before evaluating recovery.

### Remediation Finding

The rule is restored without modifying the event pattern, queue policy, or target configuration.

---

## 25. Recovery Verification — ORD-1003

### Step 1 — Create Recovery Event

```bash
cat > recovery-event.json <<EOF
[
  {
    "Source": "com.lab01.orders",
    "DetailType": "OrderCreated",
    "Detail": "{\"order_id\":\"ORD-1003\",\"status\":\"RECOVERY\"}",
    "EventBusName": "$BUS_NAME"
  }
]
EOF
```

### Step 2 — Publish Recovery Event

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

### Step 5 — Verify ORD-1003

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(.detail.order_id == "ORD-1003")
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

### Step 8 — Delete Verified Recovery Event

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

  echo "Recovery message not verified. Investigate before cleanup."

fi
```

### Recovery Results

| Component | Baseline | Fault | Recovery |
|---|---|---|---|
| Event Bus | Available | Available | Available |
| Rule State | ENABLED | DISABLED | ENABLED |
| Event Pattern | Correct | Correct | Correct |
| Target | Attached | Attached | Attached |
| SQS Policy | Correct | Correct | Correct |
| PutEvents | Successful | Successful | Successful |
| Event | ORD-1001 | ORD-1002 | ORD-1003 |
| SQS Receipt | Verified | Not observed | Verified |

### Event Recovery Consideration

Re-enabling the rule does not automatically replay an event published while the rule was disabled.

For critical workloads, use an EventBridge archive or another durable event source and implement safe replay or republishing procedures.

EventBridge archive and replay troubleshooting is covered in Lab 08.

---

## 26. Cloud Security Engineering Considerations

### Least Privilege

Restrict access to rule-management actions such as DisableRule, EnableRule, PutRule, and DeleteRule.

### Change Management

Rule-state modifications can disrupt business workflows and should be reviewed.

### Resource-Based Authorization

Restrict the SQS queue policy to the intended EventBridge rule ARN.

### Event Data Protection

Avoid embedding secrets or unnecessary confidential data in EventBridge event payloads.

### Monitoring

Monitor rule and target activity in CloudWatch.

### CloudTrail Auditability

Review rule-management activity through CloudTrail when investigating unexpected configuration changes.

### Infrastructure as Code

Manage event buses, rules, targets, and queue policies through reviewed infrastructure deployments.

### Event Recovery

Use archives or durable event sources when event recovery is a business requirement.

### Idempotency

Design downstream consumers to handle duplicate or replayed events.

### Key Security Principle

**An EventBridge rule can have a valid event pattern, target, and permissions but still fail to route events because it is disabled.**

---

## 27. Cost Management and Production Prevention

### Potential AWS Charges

| Resource | Cost Consideration |
|---|---|
| Custom EventBridge Bus | Custom event ingestion usage |
| EventBridge Rule | Relevant event processing usage |
| SQS Queue | API requests |
| CloudWatch | Monitoring usage |
| IAM | No separate standard IAM charge |

### Cost Controls

- Use only a small number of test events.
- Avoid repeated event publishing.
- Do not create unnecessary compute resources.
- Remove targets and rules after testing.
- Delete temporary event buses and queues.

### Prevention Strategies

**Infrastructure as Code:** Define rules in Terraform or CloudFormation.

**Change Reviews:** Review rule-state modifications.

**Monitoring:** Detect missing expected rule activity.

**Deployment Testing:** Verify actual event delivery after infrastructure changes.

**Recovery Planning:** Use archive and replay where appropriate.

**Permission Reviews:** Keep SQS target policies scoped to the correct rule ARN.

### Troubleshooting Decision Tree

```text
EventBridge Event Missing
           |
           v
Check PutEvents
           |
           v
Check Event Bus
           |
           v
Describe Rule
           |
      +----+----+
      |         |
   DISABLED   ENABLED
      |         |
      v         v
 Enable Rule  Test Pattern
      |         |
      |         v
      |      Check Target
      |         |
      +----+----+
           |
           v
Check Target Permissions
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
cat > lab01-resources.env <<EOF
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

chmod 600 lab01-resources.env
```

### Step 2 — Restore Later

```bash
source lab01-resources.env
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

Confirm:

```text
Project = EventBridge-Troubleshooting-Lab01
```

### Step 5 — Verify Final Rule State

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --query '{Name:Name,State:State,Arn:Arn}' \
  --region "$AWS_REGION"
```

Expected:

```text
State = ENABLED
```

### Step 6 — Remove SQS Target

```bash
aws events remove-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --ids "$TARGET_ID" \
  --region "$AWS_REGION" \
  > evidence/targets-removed.json
```

### Step 7 — Verify Target Removal

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/targets-removed.json
```

Expected:

```text
true
```

### Step 8 — Delete EventBridge Rule

```bash
aws events delete-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Step 9 — Delete Event Bus

```bash
aws events delete-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Step 10 — Delete SQS Queue

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Step 11 — Verify Cleanup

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

Expected: resource-not-found errors after deletion completes.

### Cleanup Summary

| Resource | Expected Final State |
|---|---|
| EventBridge Event Bus | Deleted |
| EventBridge Rule | Deleted |
| SQS Target | Removed |
| SQS Queue | Deleted |
| Queue Resource Policy | Removed with queue |
| IAM Roles | None created |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-EB-001 |
| AWS Services | EventBridge, SQS |
| Region | us-east-1 |
| Event Bus | eb-lab01-order-bus |
| Rule | eb-lab01-order-rule |
| Target | eb-lab01-order-queue |
| Fault Type | Disabled rule |
| Baseline Event | ORD-1001 |
| Fault Event | ORD-1002 |
| Recovery Event | ORD-1003 |
| Root Cause | EventBridge rule DISABLED |
| Remediation | Enable rule |
| Verification | SQS message receipt |
| Incident Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured WSL2 and AWS CLI |
| Event Bus | Created custom bus |
| Queue | Created SQS target |
| Rule | Created enabled rule |
| Permissions | Configured queue policy |
| Target | Attached SQS |
| Baseline | Delivered ORD-1001 |
| Fault Injection | Disabled rule |
| Detection | ORD-1002 not received |
| Investigation | Checked rule state |
| Pattern Test | Confirmed pattern matches |
| Root Cause | Rule disabled |
| Remediation | Enabled rule |
| Recovery | Delivered ORD-1003 |
| Monitoring | Reviewed CloudWatch metrics |
| Cleanup | Removed temporary resources |

This describes the simulated exercise, not measured production timestamps.

### Interview Questions and Answers

**Q1. What is an EventBridge event bus?**

A resource that receives events and makes them available for rule matching.

**Q2. What is an EventBridge rule?**

A configuration that matches events according to an event pattern and sends matching events to targets.

**Q3. What is an EventBridge target?**

The destination resource that receives events from a rule.

**Q4. Why might PutEvents succeed while SQS receives nothing?**

The rule might be disabled, use an incorrect pattern, reference another event bus, lack a target, or have delivery permission problems.

**Q5. What happens when a rule is disabled?**

It stops matching incoming events once the state change takes effect.

**Q6. How do you inspect rule state?**

Use `aws events describe-rule`.

**Q7. How do you disable a rule?**

Use `aws events disable-rule`.

**Q8. How do you enable a rule?**

Use `aws events enable-rule`.

**Q9. Does disabling a rule remove its target?**

No. The configured target remains associated with the rule.

**Q10. Why use TestEventPattern?**

To determine whether a sample event matches a JSON event pattern.

**Q11. Does TestEventPattern prove the rule is enabled?**

No.

**Q12. What permission does EventBridge need to send to SQS?**

`sqs:SendMessage`, authorized by the destination queue policy for this setup.

**Q13. What is the EventBridge service principal?**

`events.amazonaws.com`.

**Q14. What does aws:SourceArn do?**

It restricts the queue permission to requests originating from the intended EventBridge rule.

**Q15. Which CloudWatch metrics help investigate rule activity?**

TriggeredRules, MatchedEvents, Invocations, and FailedInvocations, where applicable.

**Q16. Why might FailedInvocations remain zero when a rule is disabled?**

Because EventBridge does not attempt target invocation for events that the disabled rule does not match.

**Q17. Does enabling a rule replay previously missed events?**

No. Replay requires a separately configured archive or other recovery mechanism.

**Q18. What is the difference between a disabled rule and a target invocation failure?**

A disabled rule does not route the event. A target invocation failure occurs after routing reaches the target-invocation stage.

**Q19. How can you prevent accidental rule disabling?**

Use IAM restrictions, infrastructure as code, deployment reviews, and monitoring.

**Q20. How would you explain this lab in an interview?**

I created a custom Amazon EventBridge bus and configured a rule to match order-created events.

I attached an SQS queue as the target and configured a least-privilege resource policy allowing EventBridge to send messages.

I verified a healthy baseline by publishing an event and receiving it from SQS.

Next, I deliberately disabled the EventBridge rule while keeping the event pattern, target, and SQS authorization unchanged.

EventBridge continued accepting published events, but the disabled rule no longer routed them.

I investigated the event bus, rule state, target configuration, event pattern, and CloudWatch metrics.

I identified the disabled rule as the root cause.

I enabled the rule and verified successful delivery of another order event.

This demonstrated production-style EventBridge troubleshooting, fault isolation, configuration remediation, and end-to-end verification.

---

## 30. Repository Structure, Lessons Learned, and Final Outcome

### Repository Structure

```text
aws-eventbridge-troubleshooting-labs/
│
├── README.md
│
├── 01-eventbridge-rule-not-triggering/
│   ├── README.md
│   ├── .gitignore
│   ├── event-pattern.json
│   ├── targets.json
│   ├── baseline-event.json
│   ├── fault-event.json
│   ├── recovery-event.json
│   ├── test-event.json
│   ├── sqs-queue-policy.json
│   ├── queue-attributes.json
│   ├── lab01-resources.env
│   │
│   └── evidence/
│       ├── event-bus-created.json
│       ├── event-bus-baseline.json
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
│       ├── rule-after-fault.json
│       ├── targets-during-fault.json
│       ├── fault-start.txt
│       ├── fault-publish.json
│       ├── fault-receive.json
│       ├── queue-counts-during-fault.json
│       ├── caller-identity.json
│       ├── bus-during-fault.json
│       ├── rule-investigation.json
│       ├── targets-investigation.json
│       ├── queue-policy-investigation.json
│       ├── pattern-test.json
│       ├── triggered-rules.json
│       ├── invocations.json
│       ├── failed-invocations.json
│       ├── rule-after-remediation.json
│       ├── targets-after-remediation.json
│       ├── recovery-publish.json
│       ├── recovery-receive.json
│       └── targets-removed.json
│
├── 02-incorrect-event-pattern/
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
01-eventbridge-rule-not-triggering/
├── README.md
├── .gitignore
├── event-pattern.json
├── targets.json
├── baseline-event.json
├── fault-event.json
├── recovery-event.json
└── test-event.json
```

Generated AWS policies, private evidence, and account-specific environment variables are excluded from Git by default.

All commands needed to recreate them are documented in this README.

### Recommended `.gitignore`

```gitignore
# Private AWS evidence
evidence/

# Generated account-specific policies
sqs-queue-policy.json
queue-attributes.json

# Local environment
lab01-resources.env
.env
.env.*

# Logs and credentials
*.log
*.pem
*.key

# Python
__pycache__/
*.pyc
```

### Skills Demonstrated

- Amazon EventBridge.
- Custom event buses.
- EventBridge rules.
- Event patterns.
- EventBridge targets.
- Amazon SQS integration.
- EventBridge PutEvents.
- EventBridge PutRule.
- EventBridge PutTargets.
- EventBridge DisableRule.
- EventBridge EnableRule.
- EventBridge DescribeRule.
- EventBridge TestEventPattern.
- SQS resource policies.
- `events.amazonaws.com`.
- `sqs:SendMessage`.
- `aws:SourceArn`.
- EventId correlation.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq.
- CloudWatch metrics.
- Controlled fault injection.
- Event routing troubleshooting.
- Root cause analysis.
- Configuration remediation.
- Production incident response.
- Cloud security engineering.
- AWS cleanup.

### Lessons Learned

This lab demonstrates how EventBridge rule state affects event routing.

We created a custom EventBridge bus, configured an enabled rule, and connected it to an SQS queue.

We established a healthy baseline by publishing ORD-1001 and verifying successful delivery.

We then deliberately disabled the rule while keeping the event pattern, SQS target, and resource permissions unchanged.

EventBridge continued accepting order events, but the disabled rule stopped routing them after the state change became effective.

We investigated the event bus, rule state, event pattern, target, queue policy, and CloudWatch metrics.

The root cause was the disabled EventBridge rule.

We enabled the rule and verified successful delivery of ORD-1003.

Finally, we reviewed security, monitoring, costs, and cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-EB-001 |
| Scenario | EventBridge Rule Not Triggering |
| Event Bus | eb-lab01-order-bus |
| Rule | eb-lab01-order-rule |
| SQS Target | eb-lab01-order-queue |
| Region | us-east-1 |
| Baseline Event | ORD-1001 |
| Baseline Delivery | Successful |
| Fault Injection | Disable rule |
| Fault Event | ORD-1002 |
| Fault Observation | No SQS delivery observed |
| Root Cause | Rule state DISABLED |
| Remediation | Enable rule |
| Recovery Event | ORD-1003 |
| Recovery Delivery | Verified |
| CloudWatch | Investigated |
| Security Review | Covered |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon EventBridge rules are essential components of AWS event-driven architectures.

An event bus can accept application events successfully even when the rules intended to process those events are disabled.

Cloud Engineers and Cloud Security Engineers must investigate publishing, rule state, event patterns, targets, and destination permissions as separate stages.

This lab demonstrates how to reproduce a disabled-rule incident, isolate its root cause, restore the rule, and verify successful target delivery.

**Key Takeaway:** A successful PutEvents response does not guarantee that an EventBridge rule triggered. Always verify the rule state, event pattern, target configuration, and actual destination receipt.

---

## Official AWS Documentation

- [Amazon EventBridge User Guide](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-what-is.html)
- [Troubleshooting Amazon EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-troubleshooting.html)
- [Amazon EventBridge Rules](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-rules.html)
- [EventBridge Event Patterns](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-event-patterns.html)
- [EventBridge Resource-Based Policies](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-use-resource-based.html)
- [EventBridge SQS Targets](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-targets.html)
- [Monitoring EventBridge with CloudWatch](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-monitoring.html)
- [AWS CLI — PutEvents](https://docs.aws.amazon.com/cli/latest/reference/events/put-events.html)
- [AWS CLI — PutRule](https://docs.aws.amazon.com/cli/latest/reference/events/put-rule.html)
- [AWS CLI — PutTargets](https://docs.aws.amazon.com/cli/latest/reference/events/put-targets.html)
- [AWS CLI — DisableRule](https://docs.aws.amazon.com/cli/latest/reference/events/disable-rule.html)
- [AWS CLI — EnableRule](https://docs.aws.amazon.com/cli/latest/reference/events/enable-rule.html)
- [AWS CLI — DescribeRule](https://docs.aws.amazon.com/cli/latest/reference/events/describe-rule.html)
- [AWS CLI — TestEventPattern](https://docs.aws.amazon.com/cli/latest/reference/events/test-event-pattern.html)
- [Amazon EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)