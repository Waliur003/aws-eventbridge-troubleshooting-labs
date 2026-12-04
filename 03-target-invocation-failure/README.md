# Lab 03 — Amazon EventBridge Target Invocation Failure

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to troubleshoot an Amazon EventBridge target invocation failure caused by an incorrect target ARN.

Amazon EventBridge is a serverless event-routing service that connects applications, AWS services, and event-driven workloads.

EventBridge rules evaluate incoming events and route matching events to configured targets such as AWS Lambda, Amazon SQS, Amazon SNS, Step Functions, and other AWS services.

However, successfully publishing an event and matching an EventBridge rule do not guarantee that its target receives the event.

Target invocation failures can occur because of:

- Incorrect target ARNs.
- Deleted destination resources.
- Missing target permissions.
- Incorrect resource-based policies.
- AWS KMS permission failures.
- Target service errors.
- Target throttling.
- Invalid target configurations.
- Retry exhaustion.

In production, these failures can interrupt business workflows, security monitoring, automated remediation, and application integrations.

In this lab, we create a custom EventBridge event bus, an enabled rule, a primary SQS queue, and a diagnostic dead-letter queue (DLQ).

We configure the appropriate resource-based permissions and verify that order events are delivered successfully.

Next, we deliberately replace the valid target ARN with an ARN pointing to an SQS queue that does not exist.

The EventBridge rule remains enabled, its event pattern continues matching events, and the event bus continues accepting publications.

However, EventBridge cannot successfully deliver notifications to the nonexistent target.

We investigate the incident using EventBridge target configuration, CloudWatch metrics, and EventBridge DLQ diagnostic attributes.

After identifying the root cause, we restore the correct SQS target ARN, publish a recovery event, and verify successful delivery.

Finally, we review production reliability, cloud security controls, monitoring, costs, and resource cleanup.

**Primary Learning Outcome:** Understand how to distinguish an EventBridge target invocation failure from a disabled rule or incorrect event pattern, and how to diagnose failures using a target DLQ.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-EB-003 |
| Lab Name | Target Invocation Failure |
| Difficulty | Intermediate–Advanced |
| Primary Service | Amazon EventBridge |
| Destination Service | Amazon SQS |
| Monitoring | Amazon CloudWatch |
| Supporting Services | AWS IAM, AWS STS |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| Event Bus | `eb-lab03-order-bus` |
| EventBridge Rule | `eb-lab03-order-rule` |
| Primary SQS Queue | `eb-lab03-order-queue` |
| Diagnostic DLQ | `eb-lab03-target-dlq` |
| Target ID | `OrderQueueTarget` |
| Event Source | `com.lab03.orders` |
| Event Detail Type | `OrderCreated` |
| Rule State | ENABLED |
| Baseline Event | ORD-3001 |
| Fault Event | ORD-3002 |
| Recovery Event | ORD-3003 |
| Fault Injection | Nonexistent SQS target ARN |
| Expected Error | RESOURCE_NOT_FOUND |
| Root Cause | Invalid target ARN |
| Remediation | Restore correct target ARN |
| Verification | SQS message receipt |
| Incident Evidence | EventBridge DLQ message attributes |
| Project Tag | EventBridge-Troubleshooting-Lab03 |

### Incident Classification

**Category:** Event-Driven Application Integration Failure

**Affected Component:** EventBridge Rule Target

**Failure Type:** Target Resource Not Found

**Business Impact:** Events are published and matched but cannot reach the intended destination.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon EventBridge event routing.
2. EventBridge event buses.
3. EventBridge rules.
4. Event patterns.
5. EventBridge targets.
6. Target ARNs.
7. Amazon SQS integration.
8. EventBridge target invocation.
9. Target configuration errors.
10. EventBridge PutTargets API.
11. EventBridge ListTargetsByRule API.
12. EventBridge PutEvents API.
13. EventBridge TestEventPattern API.
14. SQS resource-based policies.
15. EventBridge service principals.
16. EventBridge target dead-letter queues.
17. Retry policies.
18. EventBridge diagnostic message attributes.
19. RESOURCE_NOT_FOUND failures.
20. EventId correlation.
21. CloudWatch target invocation metrics.
22. Controlled fault injection.
23. Production incident investigation.
24. AWS CLI troubleshooting.
25. Linux Bash and jq.
26. Root cause analysis.
27. Five Whys methodology.
28. Least-privilege remediation.
29. Cloud Security Engineering.
30. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce platform uses Amazon EventBridge to distribute order-created events.

The architecture contains:

- An application publishing order events.
- A custom EventBridge event bus.
- An enabled EventBridge rule.
- A Standard SQS queue receiving matching events.
- A downstream order-processing service.

### Expected Behavior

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
Event Pattern Matches
       |
       v
SQS Target
       |
       v
Order Queue
       |
       v
Order Processing
```

### Production Failure

During an infrastructure deployment, an engineer changes the EventBridge rule's target ARN.

The updated ARN references an SQS queue that does not exist.

The EventBridge rule remains enabled.

The event pattern continues matching events.

PutEvents continues accepting publications.

However, the target invocation fails because the configured destination resource does not exist.

### Symptoms

- PutEvents succeeds.
- EventBridge returns an EventId.
- The rule remains ENABLED.
- The event pattern matches correctly.
- The configured target ARN is incorrect.
- The intended SQS queue receives no new event.
- Target invocation failures are observable through EventBridge metrics.
- The diagnostic DLQ may receive the failed event and error metadata.

### Business Impact

- Delayed order processing.
- Incomplete application workflows.
- Missing operational notifications.
- Failed automation.
- Potential security-event delivery failures.
- Increased incident response time.

### Incident Objective

Identify the incorrect target ARN, investigate delivery failures, restore the intended destination, and verify successful end-to-end event routing.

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
                Correct SQS ARN
                       |
                       v
                 SQS Queue
                       |
                       v
                ORD-3001 Received

       Target Failure Handling
                       |
                       v
                Diagnostic DLQ
```

### Faulty Architecture

```text
              E-Commerce Application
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
              Incorrect Target ARN
                       |
                       v
              Nonexistent SQS Queue
                       |
                       X
                Delivery Failure
                       |
                       v
              EventBridge DLQ
                       |
                       v
              Error Information
```

### Recovered Architecture

```text
                EventBridge Bus
                       |
                       v
                  Enabled Rule
                       |
                       v
                 Matching Event
                       |
                       v
               Correct Target ARN
                       |
                       v
                   SQS Queue
                       |
                       v
                ORD-3003 Received
```

### AWS Components

| Component | Purpose |
|---|---|
| EventBridge Bus | Receives application events |
| EventBridge Rule | Matches incoming events |
| Event Pattern | Defines routing conditions |
| Target Configuration | Specifies destination ARN |
| Main SQS Queue | Receives order events |
| Diagnostic DLQ | Preserves eligible failed deliveries |
| SQS Queue Policy | Authorizes EventBridge delivery |
| CloudWatch | Provides invocation metrics |
| AWS IAM | Controls AWS authorization |
| AWS STS | Identifies the AWS caller |
| AWS CLI | Creates and investigates resources |
| Bash | Runs troubleshooting commands |
| jq | Processes JSON evidence |

---

## 05. Understanding EventBridge Target Invocation

EventBridge target invocation occurs after an event successfully matches a rule.

### Event Processing Stages

```text
Event Published
       |
       v
Event Bus Accepts Event
       |
       v
Rule Evaluates Pattern
       |
       v
Event Matches
       |
       v
EventBridge Invokes Target
       |
       v
Destination Receives Event
```

### Important Distinction

There are three separate failure stages:

| Stage | Example Failure |
|---|---|
| Rule activation | Rule is disabled |
| Event matching | Incorrect event pattern |
| Target invocation | Incorrect target ARN |

### Comparison With Previous Labs

**Lab 01 — Rule Not Triggering**

The rule was disabled.

**Lab 02 — Incorrect Event Pattern**

The rule was enabled but did not match the event.

**Lab 03 — Target Invocation Failure**

The rule is enabled and matches the event, but delivery to the configured target fails.

### Key Concept

A successful PutEvents response confirms publication acceptance.

It does not confirm successful target invocation.

---

## 06. Understanding EventBridge Target ARNs

An Amazon Resource Name (ARN) uniquely identifies an AWS resource.

### Correct SQS Target ARN

```text
arn:aws:sqs:us-east-1:123456789012:eb-lab03-order-queue
```

### Incorrect SQS Target ARN

```text
arn:aws:sqs:us-east-1:123456789012:eb-lab03-nonexistent-queue
```

The account ID shown is illustrative.

### Target ARN Components

| Component | Purpose |
|---|---|
| arn | AWS ARN prefix |
| aws | Partition |
| sqs | AWS service |
| us-east-1 | Region |
| 123456789012 | Account ID |
| Queue name | Destination resource |

### Common ARN Problems

- Typographical errors.
- Wrong AWS account.
- Wrong Region.
- Deleted resource.
- Renamed infrastructure resource.
- Incorrect Terraform output.
- Stale deployment configuration.

### Production Lesson

An ARN can be syntactically valid while pointing to a resource that does not exist.

---

## 07. Understanding EventBridge Dead-Letter Queues

An EventBridge rule target can have a dead-letter queue configured.

The DLQ stores eligible events that EventBridge cannot deliver successfully.

### Architecture

```text
EventBridge Rule
       |
       v
Target Invocation
       |
   +---+---+
   |       |
Success   Failure
   |       |
   v       v
Target   Retry Handling
           |
           v
       EventBridge DLQ
           |
           v
       Failure Metadata
```

### Why Use a DLQ?

- Preserve undelivered events.
- Investigate target failures.
- Inspect error information.
- Support controlled event recovery.
- Reduce the risk of losing important events.

### Important Distinction

An EventBridge target DLQ is configured on the EventBridge target.

It is different from an SQS redrive policy that moves messages from a source queue to an SQS dead-letter queue.

### DLQ Limitations

A DLQ does not automatically repair the target.

It does not automatically reprocess failed business events.

Recovery requires a deliberate process.

---

## 08. Understanding EventBridge Error Metadata

EventBridge DLQ messages can include diagnostic attributes.

### Relevant Attributes

| Attribute | Purpose |
|---|---|
| ERROR_CODE | Delivery error classification |
| ERROR_MESSAGE | Error details |
| RULE_ARN | Associated rule |
| TARGET_ARN | Target that failed |
| RETRY_ATTEMPTS | Retry information |
| EXHAUSTED_RETRY_CONDITION | Reason retry handling stopped |

### Example Error Code

```text
RESOURCE_NOT_FOUND
```

### Possible Meaning

The destination resource or a required related resource does not exist.

### Example Diagnostic Information

```text
ERROR_CODE = RESOURCE_NOT_FOUND

TARGET_ARN = arn:aws:sqs:us-east-1:123456789012:eb-lab03-nonexistent-queue

RULE_ARN = arn:aws:events:us-east-1:123456789012:rule/eb-lab03-order-bus/eb-lab03-order-rule
```

This is illustrative data, not an actual result from a live AWS account.

### Important Concept

Use the actual DLQ error attributes and target configuration as evidence instead of assuming every failed invocation produces the same error.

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

These are relevant AWS actions, not a complete IAM policy.

### Safety Requirements

- Use only dedicated Lab 03 resources.
- Confirm AWS account and Region.
- Never modify an existing production EventBridge target.
- Use fabricated order events.
- Verify resource ownership.
- Save healthy target configuration.
- Configure only necessary SQS permissions.
- Preserve DLQ diagnostic evidence.
- Avoid unnecessary retries.
- Delete temporary AWS resources after completion.

### Project Tag

```text
Project = EventBridge-Troubleshooting-Lab03
```

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-eventbridge-troubleshooting-labs

mkdir -p 03-target-invocation-failure

cd 03-target-invocation-failure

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

export BUS_NAME="eb-lab03-order-bus"
export RULE_NAME="eb-lab03-order-rule"

export QUEUE_NAME="eb-lab03-order-queue"
export DLQ_NAME="eb-lab03-target-dlq"

export TARGET_ID="OrderQueueTarget"

export PROJECT_TAG="EventBridge-Troubleshooting-Lab03"

export BUS_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:event-bus/${BUS_NAME}"

export RULE_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:rule/${BUS_NAME}/${RULE_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"

export DLQ_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${DLQ_NAME}"

export WRONG_QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:eb-lab03-nonexistent-queue"
```

### Step 5 — Verify Variables

```bash
echo "$AWS_REGION"
echo "$ACCOUNT_ID"
echo "$BUS_ARN"
echo "$RULE_ARN"
echo "$QUEUE_ARN"
echo "$DLQ_ARN"
echo "$WRONG_QUEUE_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Private AWS troubleshooting evidence
evidence/

# Generated AWS policies and attributes
sqs-policy.json
dlq-policy.json
queue-attributes.json
dlq-attributes.json

# Local resource configuration
lab03-resources.env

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

### Step 2 — Check Main Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

### Step 3 — Check Diagnostic DLQ

```bash
aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --region "$AWS_REGION"
```

### Expected Result

For a new lab, these resources should not exist.

Do not overwrite existing resources without verifying that they belong to this exercise.

---

## 12. Create Custom EventBridge Bus

### Step 1 — Create Event Bus

```bash
aws events create-event-bus \
  --name "$BUS_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/bus-created.json
```

### Step 2 — Describe Bus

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

The custom EventBridge bus is available for publishing order events.

---

## 13. Create Main SQS Queue and Diagnostic DLQ

### Step 1 — Create Main Queue

```bash
aws sqs create-queue \
  --queue-name "$QUEUE_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/queue-created.json
```

### Step 2 — Retrieve Main Queue URL

```bash
export QUEUE_URL=$(aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 3 — Create Diagnostic DLQ

```bash
aws sqs create-queue \
  --queue-name "$DLQ_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/dlq-created.json
```

### Step 4 — Retrieve DLQ URL

```bash
export DLQ_URL=$(aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 5 — Verify Main Queue

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names QueueArn \
  --region "$AWS_REGION" \
  > evidence/queue-baseline.json
```

### Step 6 — Verify DLQ

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names QueueArn \
  --region "$AWS_REGION" \
  > evidence/dlq-baseline.json
```

### Step 7 — Validate Both ARNs

```bash
jq -e \
  --arg arn "$QUEUE_ARN" \
  '.Attributes.QueueArn == $arn' \
  evidence/queue-baseline.json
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

for both checks.

### Expected Outcome

Two dedicated SQS queues are available:

- Primary queue for normal order events.
- Diagnostic DLQ for eligible failed EventBridge target deliveries.

---

## 14. Create the EventBridge Rule

### Step 1 — Create Event Pattern

Create `event-pattern.json`:

```bash
cat > event-pattern.json <<'EOF'
{
  "source": ["com.lab03.orders"],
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
  --description "Lab 03 order processing with target invocation diagnostics" \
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

### Step 6 — Inspect Rule

```bash
jq '{
  Name,
  Arn,
  State,
  EventPattern
}' evidence/rule-baseline.json
```

### Expected Outcome

An enabled EventBridge rule is ready to route order-created events.

---

## 15. Configure SQS Resource-Based Permissions

The main queue and diagnostic DLQ must authorize EventBridge to send messages.

### Step 1 — Generate Main Queue Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowEventBridgeLab03",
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
  }' > sqs-policy.json
```

### Step 2 — Apply Main Queue Policy

```bash
jq -n \
  --arg policy "$(jq -c . sqs-policy.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json

aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 3 — Generate Diagnostic DLQ Policy

```bash
jq -n \
  --arg dlq "$DLQ_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowEventBridgeLab03DLQ",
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

### Step 4 — Apply DLQ Policy

```bash
jq -n \
  --arg policy "$(jq -c . dlq-policy.json)" \
  '{Policy:$policy}' \
  > dlq-attributes.json

aws sqs set-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attributes file://dlq-attributes.json \
  --region "$AWS_REGION"
```

### Step 5 — Save Policy Evidence

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-baseline.json
```

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/dlq-policy-baseline.json
```

### Step 6 — Inspect Policies

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-baseline.json | jq .
```

```bash
jq -r '.Attributes.Policy' \
  evidence/dlq-policy-baseline.json | jq .
```

### Step 7 — Validate Main Queue Permission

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

### Step 8 — Validate DLQ Permission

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

Only the intended EventBridge rule is authorized by these queue policies to send messages to the lab queues.

---

## 16. Configure the Healthy EventBridge Target

### Step 1 — Create `healthy-target.json`

```bash
jq -n \
  --arg id "$TARGET_ID" \
  --arg arn "$QUEUE_ARN" \
  --arg dlq "$DLQ_ARN" \
  '[{
    Id: $id,
    Arn: $arn,
    DeadLetterConfig: {
      Arn: $dlq
    },
    RetryPolicy: {
      MaximumRetryAttempts: 0,
      MaximumEventAgeInSeconds: 60
    }
  }]' > healthy-target.json
```

### Retry Policy Explanation

| Setting | Value |
|---|---|
| MaximumRetryAttempts | 0 |
| MaximumEventAgeInSeconds | 60 |

The lab uses bounded retry settings to simplify investigation.

EventBridge may classify missing targets as nonretryable errors and send eligible failed events to the DLQ without repeated target attempts.

Production systems should use retry settings appropriate for their reliability requirements.

### Step 2 — Attach Target

```bash
aws events put-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --targets file://healthy-target.json \
  --region "$AWS_REGION" \
  > evidence/healthy-target-created.json
```

### Step 3 — Verify API Result

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/healthy-target-created.json
```

Expected:

```text
true
```

### Step 4 — List Targets

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/healthy-target-baseline.json
```

### Step 5 — Validate Target and DLQ

```bash
jq -e \
  --arg target "$QUEUE_ARN" \
  --arg dlq "$DLQ_ARN" '
  [
    .Targets[]
    | select(
        .Id == "OrderQueueTarget"
        and .Arn == $target
        and .DeadLetterConfig.Arn == $dlq
      )
  ]
  | length == 1
' evidence/healthy-target-baseline.json
```

Expected:

```text
true
```

### Healthy Target Architecture

```text
EventBridge Bus
       |
       v
Enabled Rule
       |
       v
SQS Target
       |
       v
Main Order Queue

If Delivery Fails
       |
       v
Diagnostic DLQ
```

---

## 17. Establish Healthy Baseline — ORD-3001

### Step 1 — Create Baseline Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab03.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-3001",
      status: "BASELINE"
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

### Step 5 — Verify ORD-3001

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .source == "com.lab03.orders"
        and .["detail-type"] == "OrderCreated"
        and .detail.order_id == "ORD-3001"
      )
  ]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

Repeat the receive command if the message is not immediately available.

### Step 6 — Capture Baseline EventId

```bash
export BASELINE_EVENT_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/baseline-publish.json)
```

### Step 7 — Correlate EventId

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

### Step 8 — Delete Verified Baseline Message

```bash
export BASELINE_RECEIPT=$(jq -r \
  --arg id "$BASELINE_EVENT_ID" '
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

### Step 9 — Check Diagnostic DLQ

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-attribute-names All \
  --message-system-attribute-names All \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/dlq-baseline-receive.json
```

Expected: no failed-delivery message for the baseline event.

### Healthy Baseline Summary

| Check | Expected Result |
|---|---|
| Event Bus | Healthy |
| Rule State | ENABLED |
| Event Pattern | Correct |
| Main Target ARN | Correct |
| SQS Queue | Exists |
| Queue Policy | Correct |
| PutEvents | Successful |
| ORD-3001 | Received |
| Diagnostic DLQ | No baseline failure |

**Do not inject the fault until ORD-3001 is successfully received.**

---

## 18. Fault Injection — Nonexistent SQS Target

### Objective

Replace the correct EventBridge target ARN with an ARN referencing a nonexistent SQS queue.

Keep the rule, event pattern, and diagnostic DLQ unchanged.

### Step 1 — Save Healthy Target

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/target-before-fault.json
```

### Step 2 — Verify the Wrong Queue Does Not Exist

```bash
aws sqs get-queue-url \
  --queue-name "eb-lab03-nonexistent-queue" \
  --region "$AWS_REGION"
```

Expected: queue-not-found response.

### Step 3 — Create Faulty Target

```bash
jq -n \
  --arg id "$TARGET_ID" \
  --arg wrong "$WRONG_QUEUE_ARN" \
  --arg dlq "$DLQ_ARN" \
  '[{
    Id: $id,
    Arn: $wrong,
    DeadLetterConfig: {
      Arn: $dlq
    },
    RetryPolicy: {
      MaximumRetryAttempts: 0,
      MaximumEventAgeInSeconds: 60
    }
  }]' > faulty-target.json
```

### Step 4 — Apply Faulty Target

```bash
aws events put-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --targets file://faulty-target.json \
  --region "$AWS_REGION" \
  > evidence/fault-target-update.json
```

### Step 5 — Inspect API Result

```bash
jq . evidence/fault-target-update.json
```

### Step 6 — Check for Failed Entries

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/fault-target-update.json
```

Expected if the API accepts the nonexistent target ARN:

```text
true
```

If PutTargets rejects the configuration, inspect the returned FailedEntries and do not proceed as if the fault were installed.

### Step 7 — Retrieve Active Target

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/target-after-fault.json
```

### Step 8 — Validate Incorrect ARN

```bash
jq -e \
  --arg wrong "$WRONG_QUEUE_ARN" \
  --arg dlq "$DLQ_ARN" '
  [
    .Targets[]
    | select(
        .Id == "OrderQueueTarget"
        and .Arn == $wrong
        and .DeadLetterConfig.Arn == $dlq
      )
  ]
  | length == 1
' evidence/target-after-fault.json
```

Expected:

```text
true
```

### Step 9 — Verify Rule Remains Enabled

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-during-fault.json
```

```bash
jq -e '.State == "ENABLED"' \
  evidence/rule-during-fault.json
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
Rule: ENABLED
       |
       v
Event Pattern: Correct
       |
       v
Target ARN: Incorrect
       |
       v
Nonexistent SQS Queue
       |
       X
Target Invocation
       |
       v
Diagnostic DLQ
```

### Important Propagation Note

EventBridge target changes can take time to propagate.

Confirm the incorrect target ARN is installed before publishing the fault event.

---

## 19. Reproduce the Incident — ORD-3002

### Step 1 — Create Fault Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab03.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-3002",
      status: "FAULT"
    } | tojson),
    EventBusName: $bus
  }]' > fault-event.json
```

### Step 2 — Record Fault Time

```bash
export FAULT_TIME=$(date -u '+%Y-%m-%dT%H:%M:%SZ')

printf '%s\n' "$FAULT_TIME" \
  > evidence/fault-start.txt
```

### Step 3 — Publish ORD-3002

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

### Step 5 — Capture Fault EventId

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

### Step 8 — Verify ORD-3002 Not Observed

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson?
    | select(.detail.order_id == "ORD-3002")
  ]
  | length == 0
' evidence/fault-main-queue-receive.json
```

Expected after the faulty target configuration becomes effective:

```text
true
```

### Evidence Limitation

One empty SQS ReceiveMessage response does not prove permanent message loss.

The incorrect target ARN and any actual DLQ error information are stronger diagnostic evidence.

---

## 20. Investigate the Diagnostic DLQ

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

If no message appears, repeat the query after investigating EventBridge delivery handling, target configuration, DLQ authorization, and CloudWatch metrics.

### Step 2 — Inspect Message Body and Attributes

```bash
jq '
  .Messages[]?
  | {
      Body,
      MessageAttributes
    }
' evidence/fault-dlq-receive.json
```

### Step 3 — Extract Failure Metadata

```bash
jq '
  .Messages[]?
  | {
      error_code: .MessageAttributes.ERROR_CODE.StringValue,
      error_message: .MessageAttributes.ERROR_MESSAGE.StringValue,
      target_arn: .MessageAttributes.TARGET_ARN.StringValue,
      rule_arn: .MessageAttributes.RULE_ARN.StringValue,
      retry_attempts: .MessageAttributes.RETRY_ATTEMPTS.StringValue,
      exhausted_retry_condition:
        .MessageAttributes.EXHAUSTED_RETRY_CONDITION.StringValue
    }
' evidence/fault-dlq-receive.json
```

### Step 4 — Verify Fault EventId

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

Expected if the failed event reached the DLQ:

```text
true
```

### Step 5 — Inspect Error Code

```bash
jq -r '
  .Messages[]?
  | .MessageAttributes.ERROR_CODE.StringValue
' evidence/fault-dlq-receive.json
```

A possible result for this incident:

```text
RESOURCE_NOT_FOUND
```

Always use the actual error returned by AWS as the incident evidence.

### Step 6 — Verify Target ARN

```bash
jq -e \
  --arg arn "$WRONG_QUEUE_ARN" '
  [
    .Messages[]?
    | select(
        .MessageAttributes.TARGET_ARN.StringValue == $arn
      )
  ]
  | length > 0
' evidence/fault-dlq-receive.json
```

Expected if the DLQ message contains the incorrect target ARN:

```text
true
```

### Step 7 — Inspect the Error Message

```bash
jq -r '
  .Messages[]?
  | .MessageAttributes.ERROR_MESSAGE.StringValue
' evidence/fault-dlq-receive.json
```

### Incident Evidence

| Evidence File | Purpose |
|---|---|
| fault-publish.json | EventBridge accepted ORD-3002 |
| rule-during-fault.json | Rule remained enabled |
| target-after-fault.json | Incorrect target ARN |
| fault-main-queue-receive.json | Main queue observation |
| fault-dlq-receive.json | Failure attributes and event, if delivered |

### Important DLQ Behavior

A configured DLQ can retain a failed event after EventBridge stops attempting delivery.

The DLQ message can provide better root-cause evidence than an empty destination queue.

---

## 21. Investigate the Active AWS Configuration

### Step 1 — Verify Event Bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/bus-during-fault.json
```

### Step 2 — Retrieve Rule Configuration

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-investigation.json
```

### Step 3 — Inspect Rule

```bash
jq '{
  Name,
  Arn,
  State,
  EventPattern
}' evidence/rule-investigation.json
```

### Step 4 — Create Complete Pattern Test Event

```bash
jq -n \
  --arg account "$ACCOUNT_ID" \
  --arg region "$AWS_REGION" \
  '{
    version: "0",
    id: "11111111-2222-3333-4444-555555555555",
    source: "com.lab03.orders",
    "detail-type": "OrderCreated",
    account: $account,
    time: "2026-12-04T15:00:00Z",
    region: $region,
    resources: [],
    detail: {
      order_id: "ORD-3002",
      status: "FAULT"
    }
  }' > test-event.json
```

The fixed timestamp is illustrative test data.

### Step 5 — Test the Event Pattern

```bash
aws events test-event-pattern \
  --event-pattern file://event-pattern.json \
  --event file://test-event.json \
  --region "$AWS_REGION" \
  > evidence/pattern-test.json
```

### Step 6 — Verify Match

```bash
jq -e '.Result == true' \
  evidence/pattern-test.json
```

Expected:

```text
true
```

### Step 7 — Retrieve Configured Target

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/target-investigation.json
```

### Step 8 — Inspect Target

```bash
jq '.Targets[] | {
  Id,
  Arn,
  DeadLetterConfig,
  RetryPolicy
}' evidence/target-investigation.json
```

### Step 9 — Compare Actual and Expected ARNs

```bash
export CONFIGURED_TARGET_ARN=$(jq -r \
  --arg id "$TARGET_ID" \
  '.Targets[]
   | select(.Id == $id)
   | .Arn' \
  evidence/target-investigation.json)

echo "Expected:   $QUEUE_ARN"
echo "Configured: $CONFIGURED_TARGET_ARN"

if [[ "$CONFIGURED_TARGET_ARN" != "$QUEUE_ARN" ]]; then

  echo "ROOT CAUSE FOUND"
  echo "EventBridge target ARN is incorrect."

fi
```

### Step 10 — Verify Wrong Queue Does Not Exist

```bash
aws sqs get-queue-url \
  --queue-name "eb-lab03-nonexistent-queue" \
  --region "$AWS_REGION"
```

Expected: queue-not-found response.

### Investigation Findings

| Check | Expected Finding |
|---|---|
| Event Bus | Healthy |
| Rule | ENABLED |
| Event Pattern | Matches |
| Target Association | Present |
| Configured Target ARN | Incorrect |
| Referenced Queue | Does not exist |
| Healthy Queue | Exists |
| Queue Policy | Correct |
| Root Cause | Invalid target configuration |

---

## 22. Root Cause Analysis — Five Whys

### Primary Root Cause

The EventBridge rule's target ARN was changed to reference a nonexistent SQS queue.

### Five Whys

**Why 1 — Why wasn't ORD-3002 delivered?**

EventBridge could not successfully invoke the configured target.

**Why 2 — Why did target invocation fail?**

The target ARN referenced an SQS queue that did not exist.

**Why 3 — Why was the target ARN incorrect?**

The target configuration was changed incorrectly.

**Why 4 — Why did PutEvents still succeed?**

Event publication and destination invocation are separate stages.

**Why 5 — How could this be prevented?**

Validate target ARNs, verify destination resource existence, review infrastructure changes, configure DLQs, and monitor target invocation failures.

### Root Cause Diagram

```text
Target Configuration Modified
            |
            v
Incorrect SQS Queue ARN
            |
            v
EventBridge Rule Matches Event
            |
            v
Target Invocation Attempted
            |
            v
Destination Does Not Exist
            |
            v
Invocation Failure
            |
            v
Diagnostic DLQ
```

### Root Cause Classification

| Category | Finding |
|---|---|
| Primary Service | EventBridge |
| Target Service | Amazon SQS |
| Failure Type | Target invocation |
| Faulty Component | Target ARN |
| Expected Error | RESOURCE_NOT_FOUND |
| Rule State | ENABLED |
| Event Pattern | Correct |
| Main Queue | Healthy |
| Remediation | Restore correct target ARN |

---

## 23. CloudWatch Metrics Investigation

### Relevant EventBridge Metrics

| Metric | Purpose |
|---|---|
| TriggeredRules | Activity from triggered rules |
| Invocations | Target invocation activity |
| FailedInvocations | Failed target invocations |
| InvocationsSentToDlq | Invocations sent to DLQs |
| InvocationsFailedToBeSentToDlq | Failed DLQ delivery attempts |

### Important Custom Event Bus Detail

Use both rule and bus dimensions:

```text
EventBusName = eb-lab03-order-bus

RuleName = eb-lab03-order-rule
```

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

### Step 5 — Query InvocationsSentToDlq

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
  > evidence/invocations-sent-to-dlq.json
```

### Step 6 — Query Failed DLQ Transfers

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
  > evidence/invocations-failed-to-dlq.json
```

### Step 7 — Inspect Results

```bash
jq . evidence/triggered-rules.json

jq . evidence/invocations.json

jq . evidence/failed-invocations.json

jq . evidence/invocations-sent-to-dlq.json

jq . evidence/invocations-failed-to-dlq.json
```

### Monitoring Interpretation

CloudWatch metrics may be delayed.

Metrics may also contain activity from the healthy baseline and recovery phases.

Use timestamps and the saved fault time to distinguish the incident stages.

### Production Lesson

A successful rule match does not guarantee target delivery.

Monitoring must cover both matching and target-invocation results.

---

## 24. Remediation — Restore the Correct Target ARN

### Step 1 — Verify Main Queue Exists

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names QueueArn Policy \
  --region "$AWS_REGION" \
  > evidence/queue-before-remediation.json
```

### Step 2 — Restore Healthy Target

```bash
aws events put-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --targets file://healthy-target.json \
  --region "$AWS_REGION" \
  > evidence/target-remediation.json
```

### Step 3 — Verify API Result

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/target-remediation.json
```

Expected:

```text
true
```

### Step 4 — Retrieve Restored Target

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/target-after-remediation.json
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
' evidence/target-after-remediation.json
```

Expected:

```text
true
```

### Remediation Finding

The EventBridge rule now points to the correct SQS queue.

The event pattern and rule state remain unchanged.

Allow target configuration updates to propagate before performing recovery verification.

---

## 25. Recovery Verification — ORD-3003

### Step 1 — Create Recovery Event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab03.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-3003",
      status: "RECOVERY"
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

### Step 5 — Verify ORD-3003

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(.detail.order_id == "ORD-3003")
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

### Step 8 — Delete Verified Message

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

### Recovery Comparison

| Check | Baseline | Fault | Recovery |
|---|---|---|---|
| Event Bus | Healthy | Healthy | Healthy |
| Rule State | ENABLED | ENABLED | ENABLED |
| Event Pattern | Correct | Correct | Correct |
| Target ARN | Correct | Nonexistent | Correct |
| PutEvents | Successful | Successful | Successful |
| Main SQS Delivery | ORD-3001 | Not observed | ORD-3003 |
| Diagnostic DLQ | No baseline failure | Failure evidence if delivered | No new failure expected |
| Root Cause | None | Incorrect target ARN | Resolved |

### Recovery Note

Fixing the EventBridge target does not automatically replay events already sent to the diagnostic DLQ.

Use a controlled recovery procedure if the original event still requires processing.

---

## 26. DLQ Evidence Preservation and Cloud Security Considerations

### Preserve Diagnostic Evidence

Before deleting a failed DLQ message, capture its body and attributes.

### Retrieve DLQ Message

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-attribute-names All \
  --message-system-attribute-names All \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/dlq-final-receive.json
```

### Extract Receipt Handle for ORD-3002

```bash
export DLQ_RECEIPT=$(jq -r \
  --arg id "$FAULT_EVENT_ID" '
  .Messages[]?
  | select((.Body | fromjson | .id) == $id)
  | .ReceiptHandle
' evidence/dlq-final-receive.json)
```

### Delete Only After Preserving Evidence

```bash
if [[ -n "$DLQ_RECEIPT" ]]; then

  aws sqs delete-message \
    --queue-url "$DLQ_URL" \
    --receipt-handle "$DLQ_RECEIPT" \
    --region "$AWS_REGION"

fi
```

### Cloud Security Engineering Considerations

**Least Privilege:** Grant EventBridge only the destination permissions required.

**Target Validation:** Verify ARNs before deployment.

**Resource Policies:** Restrict SQS permissions to the intended EventBridge rule.

**Dead-Letter Queues:** Configure and protect DLQs for important events.

**Monitoring:** Investigate failed invocations and DLQ delivery failures.

**Sensitive Data:** Avoid placing secrets in EventBridge event bodies.

**Auditability:** Review changes to EventBridge targets using relevant CloudTrail management events.

**Event Recovery:** Recover failed events deliberately after verifying the target is healthy.

**Idempotency:** Downstream consumers should safely handle duplicate or replayed events.

### Security Principle

**Correct rule matching does not guarantee delivery. EventBridge target configuration and destination authorization must be independently verified.**

---

## 27. Cost Management and Production Prevention

### AWS Cost Considerations

| Resource | Potential Cost |
|---|---|
| EventBridge Custom Bus | Custom event ingestion |
| Main SQS Queue | API requests |
| Diagnostic DLQ | API requests and message storage |
| CloudWatch | Applicable monitoring usage |
| IAM | No separate standard charge |

### Cost Controls

- Use only small test events.
- Avoid continuous publishing.
- Limit retries for the controlled failure.
- Delete unused queues.
- Delete rules and targets after testing.
- Keep temporary resources clearly identified.

### Production Prevention Strategies

**Infrastructure as Code:** Manage EventBridge rules, target ARNs, policies, and DLQs through Terraform or CloudFormation.

**Target Validation:** Confirm the destination exists before deploying target changes.

**Change Reviews:** Review all changes to rule target ARNs.

**CloudWatch Monitoring:** Monitor failed invocations and DLQ activity.

**End-to-End Tests:** Verify actual SQS receipt after infrastructure changes.

**DLQ Recovery Procedures:** Document how failed events are inspected and safely reprocessed.

### Troubleshooting Decision Tree

```text
EventBridge Event Missing
          |
          v
Check PutEvents Result
          |
          v
Verify Event Bus
          |
          v
Check Rule State
          |
          v
Test Event Pattern
          |
          v
Inspect Target ARN
          |
      +---+---+
      |       |
    Wrong   Correct
      |       |
      v       v
Fix Target  Check Permissions
      |       |
      +---+---+
          |
          v
Inspect CloudWatch Metrics
          |
          v
Inspect EventBridge DLQ
          |
          v
Restore Correct Destination
          |
          v
Publish Recovery Event
          |
          v
Verify SQS Receipt
```

---

## 28. Save Environment and Cleanup

### Step 1 — Save Resource Variables

```bash
cat > lab03-resources.env <<EOF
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
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab03-resources.env
```

### Step 2 — Restore Later

```bash
source lab03-resources.env
```

### Step 3 — Verify Event Bus Ownership

```bash
aws events list-tags-for-resource \
  --resource-arn "$BUS_ARN" \
  --region "$AWS_REGION"
```

### Step 4 — Verify Main Queue Ownership

```bash
aws sqs list-queue-tags \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Step 5 — Verify Diagnostic DLQ Ownership

```bash
aws sqs list-queue-tags \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

Confirm that each resource belongs to:

```text
EventBridge-Troubleshooting-Lab03
```

### Step 6 — Verify Final Target

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/final-target.json
```

Verify the target ARN references the correct main queue.

### Step 7 — Remove Target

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

### Step 10 — Delete Custom Event Bus

```bash
aws events delete-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Step 11 — Delete Main Queue

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Step 12 — Delete Diagnostic DLQ

Only after confirming all required failure evidence has been preserved or handled:

```bash
aws sqs delete-queue \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

### Step 13 — Verify Deletion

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

Expected: resource-not-found responses after deletion completes.

### Cleanup Summary

| Resource | Expected Final State |
|---|---|
| EventBridge Event Bus | Deleted |
| EventBridge Rule | Deleted |
| Main SQS Target | Removed |
| Main SQS Queue | Deleted |
| Diagnostic DLQ | Deleted |
| Queue Policies | Removed with queues |
| IAM Roles | None created |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-EB-003 |
| AWS Services | EventBridge, SQS |
| Region | us-east-1 |
| Event Bus | eb-lab03-order-bus |
| Rule | eb-lab03-order-rule |
| Main Target | eb-lab03-order-queue |
| Diagnostic DLQ | eb-lab03-target-dlq |
| Failure Type | Target invocation |
| Fault | Nonexistent queue ARN |
| Baseline Event | ORD-3001 |
| Fault Event | ORD-3002 |
| Recovery Event | ORD-3003 |
| Expected Error | RESOURCE_NOT_FOUND |
| Root Cause | Incorrect target ARN |
| Remediation | Restore correct target |
| Verification | SQS receipt |
| Incident Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured AWS CLI |
| Event Bus | Created custom bus |
| SQS | Created main queue |
| DLQ | Created diagnostic queue |
| Rule | Created enabled rule |
| Permissions | Configured queue policies |
| Target | Attached correct SQS target |
| Baseline | Delivered ORD-3001 |
| Fault Injection | Changed target ARN |
| Detection | ORD-3002 not received |
| Investigation | Inspected target configuration |
| DLQ Analysis | Reviewed failure metadata |
| Root Cause | Nonexistent destination |
| Remediation | Restored correct ARN |
| Recovery | Delivered ORD-3003 |
| Monitoring | Reviewed CloudWatch |
| Cleanup | Removed temporary resources |

This timeline represents the simulated lab workflow, not measured production timestamps.

### Interview Questions and Answers

**Q1. What is an EventBridge target?**

A destination configured to receive events matching an EventBridge rule.

**Q2. What is target invocation?**

The process in which EventBridge attempts to deliver a matching event to its configured target.

**Q3. Why can PutEvents succeed while delivery fails?**

Publishing and target invocation are separate operations.

**Q4. What happens if a target ARN references a nonexistent resource?**

EventBridge may fail to deliver the event and record a resource-not-found error.

**Q5. How do you inspect EventBridge targets?**

Use `aws events list-targets-by-rule`.

**Q6. How do you update a target ARN?**

Use `aws events put-targets` with the correct target ID and ARN.

**Q7. What is an EventBridge DLQ?**

An SQS queue configured to receive eligible events that EventBridge cannot successfully deliver to a target.

**Q8. Does a DLQ automatically retry failed events?**

No.

**Q9. What is RESOURCE_NOT_FOUND?**

An error classification that can indicate a missing destination or related resource.

**Q10. What information can DLQ messages include?**

Error codes, error messages, rule ARNs, target ARNs, and retry information.

**Q11. Why must the DLQ have a resource policy?**

To authorize EventBridge to send failed events to the queue.

**Q12. What is the EventBridge service principal?**

`events.amazonaws.com`.

**Q13. What does aws:SourceArn protect?**

It restricts authorization to the intended EventBridge rule.

**Q14. What is FailedInvocations?**

A CloudWatch metric associated with failed target invocations.

**Q15. What is InvocationsSentToDlq?**

A metric reporting EventBridge invocations transferred to a dead-letter queue.

**Q16. What is the difference between a pattern mismatch and an invocation failure?**

A pattern mismatch prevents routing. An invocation failure occurs after an event is selected for a target.

**Q17. How do you verify a pattern matches?**

Use TestEventPattern with a complete sample event.

**Q18. Does fixing a target automatically replay events already in a DLQ?**

No.

**Q19. How can you prevent incorrect target ARNs?**

Use infrastructure as code, validate destination resources, review deployments, and perform end-to-end tests.

**Q20. How would you explain this lab in an interview?**

I created a custom EventBridge bus, configured an enabled rule, and attached an SQS queue as the destination.

I also configured a diagnostic dead-letter queue with least-privilege SQS resource policies.

I verified normal operation by publishing ORD-3001 and receiving it from the main SQS queue.

Next, I deliberately changed the EventBridge target ARN to reference a nonexistent SQS queue.

The event bus continued accepting events, and the rule remained enabled and matched the correct pattern.

However, EventBridge could not successfully invoke the configured destination.

I investigated the active target ARN, event pattern, CloudWatch metrics, and available DLQ error metadata.

I identified the nonexistent target ARN as the root cause, restored the correct target, and verified successful delivery of ORD-3003.

This demonstrated AWS event-routing troubleshooting, target invocation diagnostics, dead-letter queues, root cause analysis, and production remediation.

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
│   ├── README.md
│   ├── .gitignore
│   ├── event-pattern.json
│   ├── test-event.json
│   ├── healthy-target.json
│   ├── faulty-target.json
│   ├── baseline-event.json
│   ├── fault-event.json
│   ├── recovery-event.json
│   ├── sqs-policy.json
│   ├── dlq-policy.json
│   ├── queue-attributes.json
│   ├── dlq-attributes.json
│   ├── lab03-resources.env
│   │
│   └── evidence/
│       ├── bus-created.json
│       ├── bus-baseline.json
│       ├── queue-created.json
│       ├── dlq-created.json
│       ├── queue-baseline.json
│       ├── dlq-baseline.json
│       ├── rule-created.json
│       ├── rule-baseline.json
│       ├── queue-policy-baseline.json
│       ├── dlq-policy-baseline.json
│       ├── healthy-target-created.json
│       ├── healthy-target-baseline.json
│       ├── baseline-publish.json
│       ├── baseline-receive.json
│       ├── dlq-baseline-receive.json
│       ├── target-before-fault.json
│       ├── fault-target-update.json
│       ├── target-after-fault.json
│       ├── rule-during-fault.json
│       ├── fault-start.txt
│       ├── fault-publish.json
│       ├── fault-main-queue-receive.json
│       ├── fault-dlq-receive.json
│       ├── bus-during-fault.json
│       ├── rule-investigation.json
│       ├── pattern-test.json
│       ├── target-investigation.json
│       ├── triggered-rules.json
│       ├── invocations.json
│       ├── failed-invocations.json
│       ├── invocations-sent-to-dlq.json
│       ├── invocations-failed-to-dlq.json
│       ├── queue-before-remediation.json
│       ├── target-remediation.json
│       ├── target-after-remediation.json
│       ├── recovery-publish.json
│       ├── recovery-receive.json
│       ├── dlq-final-receive.json
│       ├── final-target.json
│       └── targets-removed.json
│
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
03-target-invocation-failure/
├── README.md
├── .gitignore
├── event-pattern.json
├── test-event.json
├── healthy-target.json
├── faulty-target.json
├── baseline-event.json
├── fault-event.json
└── recovery-event.json
```

Generated AWS policies, account-specific environment variables, and private troubleshooting evidence are excluded from Git.

All commands needed to recreate them are documented in this README.

### Recommended `.gitignore`

```gitignore
# Private AWS evidence
evidence/

# Generated AWS policies
sqs-policy.json
dlq-policy.json
queue-attributes.json
dlq-attributes.json

# Local environment
lab03-resources.env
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
- EventBridge targets.
- Target ARN validation.
- EventBridge PutTargets.
- EventBridge ListTargetsByRule.
- EventBridge PutEvents.
- EventBridge TestEventPattern.
- Amazon SQS integration.
- EventBridge target DLQs.
- SQS resource policies.
- `events.amazonaws.com`.
- `sqs:SendMessage`.
- `aws:SourceArn`.
- Retry policies.
- RESOURCE_NOT_FOUND errors.
- DLQ message attributes.
- EventId correlation.
- CloudWatch monitoring.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq.
- Controlled fault injection.
- Root cause analysis.
- Production remediation.
- Cloud Security Engineering.
- AWS resource cleanup.

### Lessons Learned

This lab demonstrates how an EventBridge rule can successfully match incoming events while failing to invoke its configured destination.

We created a custom EventBridge bus, an enabled rule, a main SQS queue, and a diagnostic DLQ.

We configured the required permissions and verified healthy delivery of ORD-3001.

Next, we deliberately changed the target ARN to reference a nonexistent queue.

The event bus continued accepting events, and the rule remained enabled.

However, the target invocation failed because the configured destination did not exist.

We investigated the target ARN, event pattern, CloudWatch metrics, and available DLQ error metadata.

We identified the incorrect target ARN as the root cause.

After restoring the correct target ARN, we verified successful delivery of ORD-3003.

Finally, we reviewed cloud security controls, monitoring, event recovery, cost management, and resource cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-EB-003 |
| Scenario | Target Invocation Failure |
| Event Bus | eb-lab03-order-bus |
| EventBridge Rule | eb-lab03-order-rule |
| Main Target | eb-lab03-order-queue |
| Diagnostic DLQ | eb-lab03-target-dlq |
| Region | us-east-1 |
| Baseline Event | ORD-3001 |
| Baseline Delivery | Successful |
| Fault Injection | Nonexistent target ARN |
| Fault Event | ORD-3002 |
| Fault Observation | Main queue does not receive event |
| Expected Error | RESOURCE_NOT_FOUND |
| Root Cause | Incorrect target ARN |
| Remediation | Restore correct target |
| Recovery Event | ORD-3003 |
| Recovery Delivery | Verified |
| Monitoring | Investigated |
| DLQ Evidence | Inspected if available |
| Security Review | Covered |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon EventBridge target invocation is a separate stage from event publication and rule matching.

An event can be published successfully and match an enabled rule while still failing to reach its destination.

Cloud Engineers and Cloud Security Engineers must investigate target ARNs, resource existence, permissions, retries, CloudWatch metrics, and dead-letter queues.

This lab demonstrates how to reproduce a target invocation failure, diagnose incorrect destination configuration, restore the correct target, and verify successful delivery.

**Key Takeaway:** Successful PutEvents and correct rule matching do not guarantee target delivery. Always verify the configured target ARN, destination availability, and actual message receipt.

---

## Official AWS Documentation

- [Amazon EventBridge User Guide](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-what-is.html)
- [EventBridge Rule Targets](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-targets.html)
- [Troubleshooting Amazon EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-troubleshooting.html)
- [EventBridge Dead-Letter Queues](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-rule-dlq.html)
- [EventBridge Retry Policies](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-rule-retry-policy.html)
- [Monitoring EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-monitoring.html)
- [EventBridge Resource-Based Policies](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-use-resource-based.html)
- [AWS CLI — PutTargets](https://docs.aws.amazon.com/cli/latest/reference/events/put-targets.html)
- [AWS CLI — ListTargetsByRule](https://docs.aws.amazon.com/cli/latest/reference/events/list-targets-by-rule.html)
- [AWS CLI — PutEvents](https://docs.aws.amazon.com/cli/latest/reference/events/put-events.html)
- [AWS CLI — TestEventPattern](https://docs.aws.amazon.com/cli/latest/reference/events/test-event-pattern.html)
- [Amazon EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)