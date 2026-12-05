# Lab 10 — Amazon EventBridge Pipes Processing Failure

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to investigate and resolve an Amazon EventBridge Pipes processing failure caused by a missing target SQS permission in the Pipe execution role.

Amazon EventBridge Pipes is a managed integration service that connects supported event sources to targets. It can also perform optional filtering, transformation, and enrichment.

EventBridge Pipes is commonly used in event-driven production environments for order processing, application integration, asynchronous workflows, security automation, and message delivery between AWS services.

However, successful processing depends on correct source permissions, target permissions, execution role configuration, and message-processing behavior.

Common causes of EventBridge Pipes processing failures include:

- Missing `sqs:ReceiveMessage` permission.
- Missing `sqs:DeleteMessage` permission.
- Missing `sqs:GetQueueAttributes` permission.
- Missing target `sqs:SendMessage` permission.
- Incorrect IAM execution role trust policy.
- Incorrect source or target ARN.
- Incorrect Pipe state.
- Invalid event filtering configuration.
- Incorrect source queue visibility timeout.
- SQS redrive policy misconfiguration.
- Target service throttling.
- Customer-managed KMS key permission errors.
- Missing CloudWatch execution logs.
- Repeated message-processing failures.

In this lab, we use **one AWS account** and create an EventBridge Pipe connecting a source Amazon SQS queue to a target Amazon SQS queue.

We also configure a source SQS dead-letter queue, dedicated IAM execution role, least-privilege IAM policy, and CloudWatch execution logging.

First, we publish a baseline order message and verify successful delivery through the Pipe.

Next, we deliberately remove the execution role's `sqs:SendMessage` permission.

The Pipe's source configuration remains correct, but target delivery becomes unauthorized.

We investigate the failure using AWS CLI, IAM policy inspection, CloudWatch execution logs, CloudWatch metrics, and SQS retry behavior.

Finally, we restore the missing permission, verify successful processing, investigate failed messages, and safely remove the AWS resources.

**Primary Learning Outcome:** Understand how EventBridge Pipes source and target authorization works, and troubleshoot production-style message-processing failures using IAM, CloudWatch, SQS, and AWS CLI.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-EB-010 |
| Lab | EventBridge Pipes Processing Failure |
| Difficulty | Advanced |
| Primary Service | Amazon EventBridge Pipes |
| Supporting Services | Amazon SQS, AWS IAM, CloudWatch |
| AWS Accounts | One account |
| Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| Pipe Name | `eb-lab10-order-pipe` |
| Source Queue | `eb-lab10-source-queue` |
| Target Queue | `eb-lab10-target-queue` |
| Source DLQ | `eb-lab10-source-dlq` |
| Execution Role | `eb-lab10-pipe-execution-role` |
| IAM Inline Policy | `EBLab10PipeAccess` |
| CloudWatch Log Group | `/aws/vendedlogs/pipes/eb-lab10-order-pipe` |
| Batch Size | 1 |
| Maximum Receive Count | 3 |
| Baseline Event | ORD-10001 |
| Fault Event | ORD-10002 |
| Recovery Event | ORD-10003 |
| Fault Injection | Remove target `sqs:SendMessage` permission |
| Root Cause | Missing target authorization in Pipe execution role |
| Remediation | Restore `sqs:SendMessage` permission |
| Project Tag | `EventBridge-Troubleshooting-Lab10` |

### Incident Classification

**Category:** Event-Driven Message Processing Failure

**Failure Type:** IAM Identity-Based Authorization

**Affected Component:** EventBridge Pipe Target Stage

**Potential Business Impact:** Incoming order messages cannot reach the fulfillment queue, resulting in processing delays, message retries, potential dead-letter queue accumulation, and interrupted downstream workflows.

---

## 02. Learning Objectives

This lab covers:

1. Amazon EventBridge Pipes architecture.
2. Event-driven application integration.
3. Amazon SQS source queues.
4. Amazon SQS target queues.
5. EventBridge Pipes execution stages.
6. EventBridge Pipes execution roles.
7. `pipes.amazonaws.com`.
8. IAM role trust policies.
9. `sts:AssumeRole`.
10. `sqs:ReceiveMessage`.
11. `sqs:DeleteMessage`.
12. `sqs:GetQueueAttributes`.
13. `sqs:SendMessage`.
14. Least-privilege IAM policies.
15. AWS CLI Pipes operations.
16. Source queue visibility timeout.
17. SQS redrive policies.
18. Dead-letter queues.
19. `maxReceiveCount`.
20. CloudWatch execution logging.
21. CloudWatch Pipes metrics.
22. Pipe state and `StateReason`.
23. Healthy baseline validation.
24. Controlled IAM fault injection.
25. Target invocation failure analysis.
26. IAM policy comparison.
27. SQS retry investigation.
28. Root cause analysis.
29. Message recovery and idempotency.
30. Production-style remediation and cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce company receives customer orders through an application.

Instead of directly sending orders to its fulfillment application, the company uses Amazon SQS to decouple order ingestion from downstream processing.

An EventBridge Pipe transfers incoming messages from the source SQS queue to the fulfillment SQS queue.

The fulfillment application processes orders independently.

This architecture improves service decoupling and allows incoming messages to be buffered during temporary processing interruptions.

### Expected Behavior

```text
Customer
    |
    v
Order Application
    |
    v
Source Amazon SQS Queue
    |
    v
Amazon EventBridge Pipe
    |
    v
Pipe Execution Role
    |
    v
Target Amazon SQS Queue
    |
    v
Fulfillment Application
    |
    v
Order Processed
```

### Incident Description

A security team deploys an updated IAM policy for the EventBridge Pipe execution role.

The deployment accidentally removes the `sqs:SendMessage` permission required to deliver messages to the target queue.

The Pipe retains the permissions needed to access its source queue.

However, the target stage cannot complete delivery.

### Observable Symptoms

- The source SQS queue accepts order messages.
- The source queue ARN is correct.
- The target queue ARN is correct.
- The execution role exists.
- Source permissions remain present.
- Target `sqs:SendMessage` permission is missing.
- The target queue does not receive the test order.
- CloudWatch may report target-stage failures.
- Source messages may be retried.
- The Pipe may eventually stop after persistent authorization errors.
- Failed messages may reach the source DLQ under applicable retry and redrive conditions.

### Business Impact

- Delayed customer order fulfillment.
- Increased message-processing latency.
- Accumulating source queue backlog.
- Possible DLQ growth.
- Missing downstream order records.
- Increased operational investigation time.
- Potential duplicate processing during recovery.
- Interrupted business workflows.

---

## 04. Healthy EventBridge Pipes Architecture

```text
                 AWS ACCOUNT
   +------------------------------------------+
   |                                          |
   |      E-Commerce Order Application        |
   |                    |                     |
   |                    v                     |
   |          Source Amazon SQS Queue         |
   |                    |                     |
   |                    v                     |
   |          Amazon EventBridge Pipe         |
   |                    |                     |
   |                    v                     |
   |           IAM Execution Role             |
   |                                          |
   |      sqs:ReceiveMessage — Allowed        |
   |      sqs:DeleteMessage  — Allowed        |
   |      sqs:SendMessage    — Allowed        |
   |                    |                     |
   |                    v                     |
   |           Target Amazon SQS Queue        |
   |                    |                     |
   |                    v                     |
   |             Fulfillment Worker           |
   |                                          |
   +------------------------------------------+

            Supporting Resources

    Source SQS Queue --> Source DLQ

    EventBridge Pipe --> CloudWatch Logs

    EventBridge Pipe --> CloudWatch Metrics
```

### Component Responsibilities

| Component | Responsibility |
|---|---|
| Order Application | Publishes incoming orders |
| Source Queue | Stores incoming order messages |
| EventBridge Pipe | Connects source and target |
| Execution Role | Authorizes SQS operations |
| Target Queue | Stores successfully delivered orders |
| Fulfillment Worker | Represents the downstream consumer |
| Source DLQ | Retains repeatedly unsuccessful source messages |
| CloudWatch Logs | Stores execution diagnostics |
| CloudWatch Metrics | Tracks pipeline activity and failures |
| AWS CLI | Creates and troubleshoots infrastructure |

### Healthy Processing Flow

1. The order application sends a message to the source SQS queue.
2. EventBridge Pipes polls the source queue.
3. The Pipe assumes its IAM execution role.
4. The execution role authorizes source queue operations.
5. The Pipe retrieves the order.
6. The Pipe invokes the target SQS queue.
7. The execution role authorizes `sqs:SendMessage`.
8. The target queue accepts the order.
9. EventBridge completes successful source-message processing.
10. The fulfillment application can process the delivered message.

---

## 05. Faulty EventBridge Pipes Architecture

```text
Order Application
       |
       v
Source SQS Queue
       |
       v
EventBridge Pipe
       |
       v
Pipe Execution Role
       |
       v
Source Permissions
       |
       v
sqs:ReceiveMessage — Allowed
       |
       v
Target Invocation
       |
       X
sqs:SendMessage — Missing
       |
       v
TARGET STAGE FAILURE
       |
       v
Message Not Delivered
       |
       v
Retry / Pipe Backoff
       |
       v
Possible Source DLQ
       |
       v
CloudWatch Investigation
```

### Failure Isolation

| Layer | Expected Incident Finding |
|---|---|
| Source queue | Healthy |
| Source message publication | Successful |
| Pipe source ARN | Correct |
| Pipe target ARN | Correct |
| Pipe execution role | Exists |
| Pipe trust policy | Correct |
| Source IAM permissions | Present |
| Target IAM permission | Missing |
| Target queue | Available |
| Target delivery | Denied |
| CloudWatch logging | Configured |
| Source DLQ | Configured |
| Root cause | Missing `sqs:SendMessage` |

### Important

A healthy source queue does not guarantee successful target delivery.

Similarly, an EventBridge Pipe can initially remain in the `RUNNING` state while target-stage processing is failing.

Always inspect both processing evidence and the Pipe's actual state.

---

## 06. Understanding EventBridge Pipes Authorization

EventBridge Pipes uses an IAM execution role to access its configured source, enrichment service when present, and target.

### Source Authorization

The execution role requires:

```text
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:GetQueueAttributes
```

These permissions allow EventBridge Pipes to retrieve source messages, inspect queue attributes, and remove successfully processed messages.

### Target Authorization

For an Amazon SQS target, the execution role requires:

```text
sqs:SendMessage
```

The permission must cover the intended target queue ARN.

### Trust Policy

The execution role must trust the EventBridge Pipes service principal:

```text
pipes.amazonaws.com
```

The trust policy allows the service to assume the execution role.

### Authorization Flow

```text
EventBridge Pipe
       |
       v
Assume Execution Role
       |
       v
Source SQS Permissions
       |
       v
Read Source Message
       |
       v
Target SQS Permission
       |
       v
SendMessage
       |
       v
Successful Processing
```

### Important

Source access and target access are separate authorization requirements.

A role that can read an SQS queue does not automatically have permission to write to another SQS queue.

In this lab, source authorization remains valid while target authorization fails.

---

## 07. EventBridge Rules vs. EventBridge Pipes

This lab differs from the previous EventBridge rule troubleshooting exercises.

| Feature | EventBridge Rules | EventBridge Pipes |
|---|---|---|
| Primary Function | Route matching events | Connect source to target |
| Source | Event bus or schedule | Supported event source |
| Event Filtering | Event patterns | Optional Pipe filtering |
| Enrichment | Not part of the classic rule workflow | Optional enrichment stage |
| Execution Role | Depends on target | Pipe execution role |
| SQS Source Polling | Not applicable to classic bus rules | Supported |
| Target Authorization | Depends on target and integration | Execution role permissions |
| SQS Source DLQ | Not applicable | SQS source redrive policy |
| Monitoring | EventBridge rule metrics | EventBridge Pipes metrics |
| Troubleshooting | Rule/target invocation | Source, enrichment, target stages |

### Lab 06 vs. Lab 10

**Lab 06 — EventBridge to SQS Failure**

Focuses on a traditional EventBridge rule delivering messages to an SQS target.

The destination SQS queue's resource-based policy is important for authorizing the EventBridge rule.

**Lab 10 — EventBridge Pipes Processing Failure**

Focuses on an EventBridge Pipe that reads from one SQS queue and delivers to another SQS queue.

The Pipe's execution role requires `sqs:SendMessage` permission for the target.

### Security Lesson

Do not assume every EventBridge integration uses the same authorization model.

Always identify the specific service integration and its required IAM permissions.

---

## 08. Understanding SQS Retry and DLQ Behavior

For an SQS-sourced EventBridge Pipe, failed message processing can result in source-message retries.

The source SQS queue controls redrive through its configured redrive policy.

### Visibility Timeout

When EventBridge retrieves an SQS message, the message becomes temporarily invisible.

If processing succeeds, the message can be deleted.

If processing fails and the message is not deleted, it may become available for another receive after its visibility timeout.

### Maximum Receive Count

The source queue's redrive policy defines:

```text
maxReceiveCount = 3
```

This lab uses a low maximum receive count to make repeated failures easier to investigate.

### Source DLQ

```text
Source SQS Queue
       |
       v
EventBridge Pipe
       |
       v
Processing Failure
       |
       v
Message Becomes Available Again
       |
       v
Repeated Receives
       |
       v
maxReceiveCount Exceeded
       |
       v
Source SQS DLQ
```

### Important Difference

An SQS-sourced Pipe uses the source queue's SQS redrive behavior.

It does not use the classic EventBridge rule target `DeadLetterConfig` for this source-message failure path.

### Production Considerations

- Configure realistic visibility timeout values.
- Monitor source queue age.
- Monitor DLQ message counts.
- Avoid unlimited retries.
- Investigate poison messages.
- Use idempotent processing.
- Preserve messages before recovery.
- Avoid duplicate order fulfillment.

---

## 09. Understanding CloudWatch Pipes Observability

Amazon EventBridge Pipes supports execution logging and CloudWatch metrics.

### Execution Logging

CloudWatch execution logs help identify problems during source, enrichment, and target processing.

Relevant failure indicators can include:

```text
TARGET_INVOCATION_FAILED
TARGET_STAGE_FAILED
EXECUTION_FAILED
```

Actual log records depend on the failure, execution stage, and configured log level.

### CloudWatch Metrics

Useful Pipes metrics include:

```text
ExecutionFailed
TargetStageFailed
TargetStagePartiallyFailed
EventCount
```

The corresponding metric namespace is:

```text
AWS/Pipes
```

### Pipe State

Important state-related fields include:

```text
CurrentState
DesiredState
StateReason
```

### Investigation Workflow

```text
Message Not Delivered
       |
       v
Inspect Pipe State
       |
       v
Inspect Execution Logs
       |
       v
Inspect CloudWatch Metrics
       |
       v
Inspect IAM Execution Role
       |
       v
Inspect SQS Source and Target
       |
       v
Identify Root Cause
```

### Security Consideration

Execution logs may contain operational details and potentially sensitive payload information.

Use appropriate access controls and retention periods.

Avoid enabling full payload logging unless there is a specific, approved troubleshooting requirement.

---

## 10. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Bash.
- jq.
- One authorized AWS account.
- Internet connectivity.
- AWS credentials with required permissions.

### Relevant AWS Permissions

```text
sts:GetCallerIdentity

pipes:CreatePipe
pipes:DescribePipe
pipes:ListPipes
pipes:StartPipe
pipes:StopPipe
pipes:DeletePipe
pipes:ListTagsForResource

iam:CreateRole
iam:GetRole
iam:PutRolePolicy
iam:GetRolePolicy
iam:DeleteRolePolicy
iam:DeleteRole
iam:ListRoleTags
iam:PassRole
iam:SimulatePrincipalPolicy

sqs:CreateQueue
sqs:GetQueueUrl
sqs:GetQueueAttributes
sqs:SetQueueAttributes
sqs:SendMessage
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:DeleteQueue
sqs:ListQueueTags

logs:CreateLogGroup
logs:DescribeLogGroups
logs:DescribeLogStreams
logs:PutRetentionPolicy
logs:FilterLogEvents
logs:DeleteLogGroup

cloudwatch:GetMetricStatistics
cloudwatch:ListMetrics
```

These are relevant actions, not a complete IAM policy.

Creating CloudWatch log delivery configurations may require additional CloudWatch Logs permissions for the deploying identity.

### Safety Rules

- Use a sandbox AWS account.
- Never perform fault injection against production queues.
- Do not modify existing production IAM roles.
- Use fabricated order messages.
- Verify account identity before deployment.
- Keep account-specific evidence private.
- Back up healthy IAM policies.
- Do not delete messages before investigating them.
- Verify resource ownership before cleanup.
- Do not manually consume from the active source queue while the Pipe is polling it.
- Delete all temporary resources after the experiment.

---

## 11. Prepare WSL2 Ubuntu and AWS Environment

### Step 1 — Create Repository Folder

```bash
cd ~/aws-eventbridge-troubleshooting-labs

mkdir -p 10-eventbridge-pipes-processing-failure

cd 10-eventbridge-pipes-processing-failure

mkdir -p evidence
```

### Step 2 — Verify Tools

```bash
aws --version

jq --version

aws sts get-caller-identity
```

If jq is not installed:

```bash
sudo apt update

sudo apt install -y jq
```

### Step 3 — Configure Region

```bash
export AWS_REGION="us-east-1"

export AWS_DEFAULT_REGION="$AWS_REGION"

export AWS_PAGER=""
```

### Step 4 — Retrieve Account ID

```bash
export ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)
```

### Step 5 — Verify Identity

```bash
echo "AWS Account: $ACCOUNT_ID"

echo "AWS Region: $AWS_REGION"

aws sts get-caller-identity
```

Confirm that the account is authorized for the lab.

---

## 12. Configure Lab Variables and Git Ignore

### Step 1 — Define Resource Names

```bash
export PIPE_NAME="eb-lab10-order-pipe"

export SOURCE_QUEUE="eb-lab10-source-queue"

export TARGET_QUEUE="eb-lab10-target-queue"

export DLQ_NAME="eb-lab10-source-dlq"

export ROLE_NAME="eb-lab10-pipe-execution-role"

export POLICY_NAME="EBLab10PipeAccess"

export LOG_GROUP="/aws/vendedlogs/pipes/eb-lab10-order-pipe"

export PROJECT_TAG="EventBridge-Troubleshooting-Lab10"
```

### Step 2 — Define Resource ARNs

```bash
export SOURCE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${SOURCE_QUEUE}"

export TARGET_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${TARGET_QUEUE}"

export DLQ_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${DLQ_NAME}"

export ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/${ROLE_NAME}"

export PIPE_ARN="arn:aws:pipes:${AWS_REGION}:${ACCOUNT_ID}:pipe/${PIPE_NAME}"
```

### Step 3 — Verify Variables

```bash
echo "$SOURCE_ARN"

echo "$TARGET_ARN"

echo "$DLQ_ARN"

echo "$ROLE_ARN"

echo "$PIPE_ARN"
```

### Step 4 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Private evidence
evidence/

# Generated AWS configurations
role-trust.json
policy-healthy.json
policy-faulty.json
source-redrive.json
source-attributes.json
pipe-source-parameters.json
pipe-log-configuration.json
lab10-resources.env

# Credentials and sensitive files
.env
.env.*
*.pem
*.key
*.log
EOF
```

### Result

The lab environment now has consistent resource names, ARNs, and a Git ignore policy.

---

## 13. Verify Existing AWS Resources

Before creating resources, verify that the names are not already being used.

### Step 1 — Check Existing Pipe

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION"
```

### Step 2 — Check Source Queue

```bash
aws sqs get-queue-url \
  --queue-name "$SOURCE_QUEUE" \
  --region "$AWS_REGION"
```

### Step 3 — Check Target Queue

```bash
aws sqs get-queue-url \
  --queue-name "$TARGET_QUEUE" \
  --region "$AWS_REGION"
```

### Step 4 — Check DLQ

```bash
aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --region "$AWS_REGION"
```

### Step 5 — Check Execution Role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME"
```

### Expected Result

For a new lab, the resources should not exist.

If any resource already exists, verify its ownership before proceeding.

---

## 14. Create Source, Target, and Dead-Letter Queues

### Step 1 — Create Source SQS Queue

```bash
aws sqs create-queue \
  --queue-name "$SOURCE_QUEUE" \
  --attributes \
    VisibilityTimeout=15,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/source-created.json
```

The 15-second visibility timeout is intentionally short for this exercise.

Production environments should use a value appropriate for their processing duration and retry requirements.

### Step 2 — Create Target SQS Queue

```bash
aws sqs create-queue \
  --queue-name "$TARGET_QUEUE" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/target-created.json
```

### Step 3 — Create Source DLQ

```bash
aws sqs create-queue \
  --queue-name "$DLQ_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/dlq-created.json
```

### Step 4 — Retrieve Queue URLs

```bash
export SOURCE_URL=$(aws sqs get-queue-url \
  --queue-name "$SOURCE_QUEUE" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")

export TARGET_URL=$(aws sqs get-queue-url \
  --queue-name "$TARGET_QUEUE" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")

export DLQ_URL=$(aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 5 — Verify Queue URLs

```bash
echo "$SOURCE_URL"

echo "$TARGET_URL"

echo "$DLQ_URL"
```

### Step 6 — Verify Queue ARNs

```bash
for URL in "$SOURCE_URL" "$TARGET_URL" "$DLQ_URL"
do
  aws sqs get-queue-attributes \
    --queue-url "$URL" \
    --attribute-names QueueArn \
    --query Attributes.QueueArn \
    --output text \
    --region "$AWS_REGION"
done
```

### Step 7 — Save Source Queue Evidence

```bash
aws sqs get-queue-attributes \
  --queue-url "$SOURCE_URL" \
  --attribute-names All \
  --region "$AWS_REGION" \
  > evidence/source-baseline.json
```

### Step 8 — Save Target Queue Evidence

```bash
aws sqs get-queue-attributes \
  --queue-url "$TARGET_URL" \
  --attribute-names All \
  --region "$AWS_REGION" \
  > evidence/target-baseline.json
```

### Step 9 — Save DLQ Evidence

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names All \
  --region "$AWS_REGION" \
  > evidence/dlq-baseline.json
```

### Result

Three queues have been created:

```text
eb-lab10-source-queue

eb-lab10-target-queue

eb-lab10-source-dlq
```

---

## 15. Configure the Source SQS Redrive Policy

### Step 1 — Generate Redrive Policy

```bash
jq -n \
  --arg dlq "$DLQ_ARN" \
  '{
    deadLetterTargetArn: $dlq,
    maxReceiveCount: 3
  }' > source-redrive.json
```

### Step 2 — Generate Queue Attributes

```bash
jq -n \
  --arg policy "$(jq -c . source-redrive.json)" \
  '{RedrivePolicy:$policy}' \
  > source-attributes.json
```

### Step 3 — Apply Redrive Configuration

```bash
aws sqs set-queue-attributes \
  --queue-url "$SOURCE_URL" \
  --attributes file://source-attributes.json \
  --region "$AWS_REGION"
```

### Step 4 — Retrieve Active Configuration

```bash
aws sqs get-queue-attributes \
  --queue-url "$SOURCE_URL" \
  --attribute-names \
    RedrivePolicy \
    VisibilityTimeout \
  --region "$AWS_REGION" \
  > evidence/source-config.json
```

### Step 5 — Inspect Redrive Policy

```bash
jq -r '.Attributes.RedrivePolicy' \
  evidence/source-config.json | jq .
```

Expected structure:

```json
{
  "deadLetterTargetArn": "arn:aws:sqs:us-east-1:ACCOUNT_ID:eb-lab10-source-dlq",
  "maxReceiveCount": 3
}
```

The actual ARN contains your AWS account ID.

### Step 6 — Verify DLQ ARN

```bash
jq -r '.Attributes.RedrivePolicy' \
  evidence/source-config.json |
jq -e \
  --arg arn "$DLQ_ARN" \
  '.deadLetterTargetArn == $arn'
```

Expected:

```text
true
```

### Step 7 — Verify Receive Count

```bash
jq -r '.Attributes.RedrivePolicy' \
  evidence/source-config.json |
jq -e '.maxReceiveCount == 3'
```

Expected:

```text
true
```

### Result

The source queue is configured to use its dedicated DLQ when the SQS redrive conditions are met.

---

## 16. Create EventBridge Pipes IAM Execution Role

### Step 1 — Generate Trust Policy

```bash
jq -n \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Effect: "Allow",
        Principal: {
          Service: "pipes.amazonaws.com"
        },
        Action: "sts:AssumeRole"
      }
    ]
  }' > role-trust.json
```

### Step 2 — Create Execution Role

```bash
aws iam create-role \
  --role-name "$ROLE_NAME" \
  --assume-role-policy-document file://role-trust.json \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  > evidence/role-created.json
```

### Step 3 — Generate Healthy IAM Policy

```bash
jq -n \
  --arg source "$SOURCE_ARN" \
  --arg target "$TARGET_ARN" \
  --arg logs "arn:aws:logs:${AWS_REGION}:${ACCOUNT_ID}:log-group:${LOG_GROUP}:*" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "ReadSourceQueue",
        Effect: "Allow",
        Action: [
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes"
        ],
        Resource: $source
      },
      {
        Sid: "SendToTargetQueue",
        Effect: "Allow",
        Action: "sqs:SendMessage",
        Resource: $target
      },
      {
        Sid: "WritePipeLogs",
        Effect: "Allow",
        Action: [
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ],
        Resource: $logs
      }
    ]
  }' > policy-healthy.json
```

### Step 4 — Attach IAM Policy

```bash
aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  --policy-document file://policy-healthy.json
```

### Step 5 — Retrieve Active IAM Policy

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/role-policy-baseline.json
```

### Step 6 — Verify Source Permissions

```bash
jq -e \
  --arg source "$SOURCE_ARN" '
  [
    .PolicyDocument.Statement[]
    | select(
        .Sid == "ReadSourceQueue"
        and .Resource == $source
        and (.Action | index("sqs:ReceiveMessage"))
        and (.Action | index("sqs:DeleteMessage"))
        and (.Action | index("sqs:GetQueueAttributes"))
      )
  ]
  | length == 1
' evidence/role-policy-baseline.json
```

Expected:

```text
true
```

### Step 7 — Verify Target Permission

```bash
jq -e \
  --arg target "$TARGET_ARN" '
  [
    .PolicyDocument.Statement[]
    | select(
        .Sid == "SendToTargetQueue"
        and .Effect == "Allow"
        and .Action == "sqs:SendMessage"
        and .Resource == $target
      )
  ]
  | length == 1
' evidence/role-policy-baseline.json
```

Expected:

```text
true
```

### Step 8 — Verify Role Trust

```bash
aws iam get-role \
  --role-name "$ROLE_NAME" \
  > evidence/role-trust-baseline.json
```

```bash
jq -e '
  [
    .Role.AssumeRolePolicyDocument.Statement[]
    | select(
        .Principal.Service == "pipes.amazonaws.com"
        and .Action == "sts:AssumeRole"
      )
  ]
  | length == 1
' evidence/role-trust-baseline.json
```

Expected:

```text
true
```

### Important

Allow IAM role and policy changes to propagate before creating the EventBridge Pipe.

---

## 17. Configure CloudWatch Execution Logging

### Step 1 — Create Log Group

```bash
aws logs create-log-group \
  --log-group-name "$LOG_GROUP" \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION"
```

### Step 2 — Configure Retention

```bash
aws logs put-retention-policy \
  --log-group-name "$LOG_GROUP" \
  --retention-in-days 7 \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Log Group ARN

```bash
export LOG_GROUP_ARN=$(aws logs describe-log-groups \
  --log-group-name-prefix "$LOG_GROUP" \
  --query "logGroups[?logGroupName=='$LOG_GROUP'].arn | [0]" \
  --output text \
  --region "$AWS_REGION")
```

### Step 4 — Verify Log Group ARN

```bash
echo "$LOG_GROUP_ARN"
```

### Step 5 — Create Pipe Logging Configuration

```bash
jq -n \
  --arg arn "$LOG_GROUP_ARN" \
  '{
    CloudwatchLogsLogDestination: {
      LogGroupArn: $arn
    },
    Level: "TRACE"
  }' > pipe-log-configuration.json
```

### Step 6 — Inspect Configuration

```bash
cat pipe-log-configuration.json | jq .
```

### Step 7 — Save Log Group Evidence

```bash
aws logs describe-log-groups \
  --log-group-name-prefix "$LOG_GROUP" \
  --region "$AWS_REGION" \
  > evidence/log-group-baseline.json
```

### Security Note

We use `TRACE` logging for troubleshooting.

However, we do not enable full execution payload logging.

Real production payloads may contain sensitive order information.

### Important

If Pipe creation fails because of CloudWatch Logs delivery permissions, investigate the deploying identity's logging permissions.

Do not grant unrestricted permissions to the Pipe execution role as a workaround.

---

## 18. Create and Configure the EventBridge Pipe

### Step 1 — Create Source Parameters

```bash
cat > pipe-source-parameters.json <<'EOF'
{
  "SqsQueueParameters": {
    "BatchSize": 1
  }
}
EOF
```

### Step 2 — Create EventBridge Pipe

```bash
aws pipes create-pipe \
  --name "$PIPE_NAME" \
  --description "Lab 10 SQS to SQS Pipes troubleshooting" \
  --role-arn "$ROLE_ARN" \
  --source "$SOURCE_ARN" \
  --target "$TARGET_ARN" \
  --source-parameters file://pipe-source-parameters.json \
  --log-configuration file://pipe-log-configuration.json \
  --desired-state RUNNING \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/pipe-created.json
```

### Step 3 — Describe Pipe

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION" \
  > evidence/pipe-baseline.json
```

### Step 4 — Inspect Pipe Configuration

```bash
jq '{
  Name,
  Arn,
  CurrentState,
  DesiredState,
  StateReason,
  Source,
  Target,
  RoleArn,
  LogConfiguration
}' evidence/pipe-baseline.json
```

### Step 5 — Verify Source, Target, and Role

```bash
jq -e \
  --arg source "$SOURCE_ARN" \
  --arg target "$TARGET_ARN" \
  --arg role "$ROLE_ARN" '
  .Source == $source
  and .Target == $target
  and .RoleArn == $role
' evidence/pipe-baseline.json
```

Expected:

```text
true
```

### Step 6 — Verify Running State

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION" \
  > evidence/pipe-state.json
```

```bash
jq -e '.CurrentState == "RUNNING"' \
  evidence/pipe-state.json
```

Expected once provisioning completes:

```text
true
```

If the Pipe is still `CREATING` or `STARTING`, repeat the state check.

### Step 7 — Verify Pipe Logging

```bash
jq '.LogConfiguration' \
  evidence/pipe-state.json
```

### Result

The EventBridge Pipe is configured to move messages from the source queue to the target queue.

---

## 19. Establish Healthy Baseline — ORD-10001

### Step 1 — Create Baseline Order

```bash
cat > baseline-order.json <<'EOF'
{
  "order_id": "ORD-10001",
  "phase": "BASELINE",
  "status": "CREATED"
}
EOF
```

### Step 2 — Publish to Source Queue

```bash
aws sqs send-message \
  --queue-url "$SOURCE_URL" \
  --message-body file://baseline-order.json \
  --region "$AWS_REGION" \
  > evidence/baseline-send.json
```

### Step 3 — Verify Message Publication

```bash
jq -e '.MessageId != null' \
  evidence/baseline-send.json
```

Expected:

```text
true
```

### Step 4 — Capture Source Message ID

```bash
export BASELINE_MESSAGE_ID=$(jq -r \
  '.MessageId' \
  evidence/baseline-send.json)

echo "$BASELINE_MESSAGE_ID"
```

### Step 5 — Receive from Target Queue

```bash
aws sqs receive-message \
  --queue-url "$TARGET_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/baseline-target-receive.json
```

Repeat if the message is not immediately available.

### Step 6 — Inspect Target Message

```bash
jq '.Messages[]?.Body' \
  evidence/baseline-target-receive.json
```

The delivered message may contain an SQS source-record envelope rather than only the original JSON payload.

We verify the order ID within the delivered message body.

### Step 7 — Verify ORD-10001

```bash
jq -e '
  [
    .Messages[]?
    | select(.Body | contains("ORD-10001"))
  ]
  | length > 0
' evidence/baseline-target-receive.json
```

Expected:

```text
true
```

### Step 8 — Retrieve Receipt Handle

```bash
export BASELINE_RECEIPT=$(jq -r '
  .Messages[]?
  | select(.Body | contains("ORD-10001"))
  | .ReceiptHandle
' evidence/baseline-target-receive.json)
```

### Step 9 — Verify Receipt Handle

```bash
test -n "$BASELINE_RECEIPT" || {
  echo "Baseline delivery not verified."
  exit 1
}
```

### Step 10 — Delete Verified Target Message

```bash
aws sqs delete-message \
  --queue-url "$TARGET_URL" \
  --receipt-handle "$BASELINE_RECEIPT" \
  --region "$AWS_REGION"
```

### Baseline Verification Matrix

| Check | Expected |
|---|---|
| Source queue | Healthy |
| Target queue | Healthy |
| Pipe configuration | Correct |
| Pipe state | RUNNING |
| Execution role | Correct |
| Source permission | Present |
| Target permission | Present |
| Source DLQ | Configured |
| CloudWatch Logs | Configured |
| ORD-10001 | Delivered |

**Do not inject the fault until ORD-10001 has been verified in the target queue.**

---

## 20. Fault Injection — Remove Target Permission

### Objective

Remove the Pipe execution role's target delivery permission while preserving source permissions.

### Step 1 — Back Up the Healthy Policy

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/policy-before-fault.json
```

### Step 2 — Generate Faulty Policy

```bash
jq '
  .Statement |= map(
    select(.Sid != "SendToTargetQueue")
  )
' policy-healthy.json > policy-faulty.json
```

### Step 3 — Compare Policies

```bash
diff -u policy-healthy.json policy-faulty.json
```

Expected difference:

```text
SendToTargetQueue statement removed
```

### Step 4 — Apply Faulty Policy

```bash
aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  --policy-document file://policy-faulty.json
```

### Step 5 — Retrieve Active Policy

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/policy-after-fault.json
```

### Step 6 — Verify Missing Target Permission

```bash
jq -e '
  [
    .PolicyDocument.Statement[]
    | select(.Sid == "SendToTargetQueue")
  ]
  | length == 0
' evidence/policy-after-fault.json
```

Expected:

```text
true
```

### Step 7 — Verify Source Permissions Remain

```bash
jq -e '
  [
    .PolicyDocument.Statement[]
    | select(
        .Sid == "ReadSourceQueue"
        and (.Action | index("sqs:ReceiveMessage"))
        and (.Action | index("sqs:DeleteMessage"))
      )
  ]
  | length == 1
' evidence/policy-after-fault.json
```

Expected:

```text
true
```

### Step 8 — Inspect Active Policy

```bash
jq '.PolicyDocument' \
  evidence/policy-after-fault.json
```

### Fault Result

```text
Source SQS Queue
       |
       v
EventBridge Pipe
       |
       v
Source Permissions — Present
       |
       v
Message Retrieved
       |
       v
Target Permission — Missing
       |
       X
sqs:SendMessage Denied
       |
       v
Target Processing Failure
```

Allow IAM changes to propagate before publishing the fault event.

---

## 21. Reproduce Processing Failure — ORD-10002

### Step 1 — Create Fault Order

```bash
cat > fault-order.json <<'EOF'
{
  "order_id": "ORD-10002",
  "phase": "TARGET_PERMISSION_FAILURE",
  "status": "CREATED"
}
EOF
```

### Step 2 — Record Incident Time

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > evidence/fault-start.txt
```

### Step 3 — Publish Fault Order

```bash
aws sqs send-message \
  --queue-url "$SOURCE_URL" \
  --message-body file://fault-order.json \
  --region "$AWS_REGION" \
  > evidence/fault-send.json
```

### Step 4 — Verify Publication

```bash
jq -e '.MessageId != null' \
  evidence/fault-send.json
```

Expected:

```text
true
```

### Step 5 — Capture Message ID

```bash
export FAULT_MESSAGE_ID=$(jq -r \
  '.MessageId' evidence/fault-send.json)

echo "$FAULT_MESSAGE_ID"
```

### Step 6 — Query Target Queue

```bash
aws sqs receive-message \
  --queue-url "$TARGET_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-target-receive.json
```

### Step 7 — Check Whether ORD-10002 Arrived

```bash
jq -e '
  [
    .Messages[]?
    | select(.Body | contains("ORD-10002"))
  ]
  | length == 0
' evidence/fault-target-receive.json
```

Expected after the faulty policy takes effect:

```text
true
```

A single empty poll does not conclusively prove an authorization failure.

### Step 8 — Inspect Pipe State

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION" \
  > evidence/pipe-during-fault.json
```

### Step 9 — Inspect Failure Fields

```bash
jq '{
  CurrentState,
  DesiredState,
  StateReason,
  RoleArn,
  Source,
  Target
}' evidence/pipe-during-fault.json
```

### Step 10 — Interpret State

Possible observations:

```text
RUNNING
STOPPING
STOPPED
```

The Pipe may continue retrying, back off, or stop after persistent authorization problems.

Inspect the actual `StateReason`.

### Important

Successful publication to the source queue does not prove successful target delivery.

The IAM policy, Pipe execution logs, metrics, and target queue must be investigated together.

---

## 22. Investigate CloudWatch Logs and Metrics

### Step 1 — Retrieve Pipe Execution Logs

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --region "$AWS_REGION" \
  > evidence/pipe-fault-logs.json
```

### Step 2 — Inspect Log Messages

```bash
jq -r '.events[]?.message' \
  evidence/pipe-fault-logs.json
```

### Step 3 — Search for Authorization Failures

```bash
jq -r '.events[]?.message' \
  evidence/pipe-fault-logs.json |
grep -Ei 'Target.*Fail|AccessDenied|not authorized|SendMessage|ExecutionFailed'
```

### Step 4 — Inspect Log Streams

```bash
aws logs describe-log-streams \
  --log-group-name "$LOG_GROUP" \
  --region "$AWS_REGION" \
  > evidence/log-streams.json
```

### Step 5 — Configure CloudWatch Time Window

```bash
export START_TIME=$(date -u -d '60 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 6 — Query Pipes Metrics

```bash
for METRIC in \
  EventCount \
  ExecutionFailed \
  TargetStageFailed \
  TargetStagePartiallyFailed
do
  aws cloudwatch get-metric-statistics \
    --namespace AWS/Pipes \
    --metric-name "$METRIC" \
    --dimensions Name=PipeName,Value="$PIPE_NAME" \
    --start-time "$START_TIME" \
    --end-time "$END_TIME" \
    --period 60 \
    --statistics Sum \
    --region "$AWS_REGION" \
    > "evidence/metric-${METRIC}.json"
done
```

### Step 7 — Inspect Metrics

```bash
for METRIC in \
  EventCount \
  ExecutionFailed \
  TargetStageFailed \
  TargetStagePartiallyFailed
do
  echo "===== $METRIC ====="

  jq '.Datapoints' \
    "evidence/metric-${METRIC}.json"
done
```

### Metrics Interpretation

| Metric | Meaning |
|---|---|
| EventCount | Event processing volume |
| ExecutionFailed | Failed Pipe executions |
| TargetStageFailed | Failed target-stage executions |
| TargetStagePartiallyFailed | Partially failed target batches |

### Step 8 — Investigate SQS Source Counts

```bash
aws sqs get-queue-attributes \
  --queue-url "$SOURCE_URL" \
  --attribute-names \
    ApproximateNumberOfMessages \
    ApproximateNumberOfMessagesNotVisible \
    RedrivePolicy \
  --region "$AWS_REGION" \
  > evidence/source-during-fault.json
```

### Step 9 — Inspect DLQ Message Count

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names ApproximateNumberOfMessages \
  --region "$AWS_REGION" \
  > evidence/dlq-during-fault.json
```

### Step 10 — Receive DLQ Message

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-system-attribute-names All \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-dlq-receive.json
```

### Step 11 — Inspect ORD-10002

```bash
jq '
  .Messages[]?
  | select(.Body | contains("ORD-10002"))
  | {
      Body,
      MessageId,
      Attributes
    }
' evidence/fault-dlq-receive.json
```

### Step 12 — Preserve Failed Payload

```bash
jq -r '
  .Messages[]?
  | select(.Body | contains("ORD-10002"))
  | .Body
' evidence/fault-dlq-receive.json \
  > evidence/fault-original-body.json
```

Only use this file for recovery if it contains a verified message body.

### Investigation Interpretation

| Evidence | Meaning |
|---|---|
| Source message accepted | Source queue available |
| Source ARN correct | Source configuration valid |
| Source permissions present | Polling access configured |
| Target queue exists | Destination resource available |
| `sqs:SendMessage` missing | Target authorization problem |
| Target-stage failure | Delivery operation unsuccessful |
| DLQ message present | Message reached redrive destination |
| Pipe stopped | Inspect `StateReason` |
| CloudWatch failure metrics | Additional processing-failure evidence |

### Important

Do not manually receive messages from the source queue while the Pipe is actively polling it.

If the DLQ is empty, the fault message may still be awaiting retry or the Pipe may have stopped.

---

## 23. Root Cause Investigation — IAM and Pipe Configuration

### Step 1 — Verify Pipe Source and Target

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION" \
  > evidence/pipe-investigation.json
```

```bash
jq -e \
  --arg source "$SOURCE_ARN" \
  --arg target "$TARGET_ARN" '
  .Source == $source
  and .Target == $target
' evidence/pipe-investigation.json
```

Expected:

```text
true
```

### Step 2 — Verify Execution Role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME" \
  > evidence/role-investigation.json
```

### Step 3 — Retrieve Execution Policy

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/policy-investigation.json
```

### Step 4 — Verify Source Access

```bash
jq -e '
  [
    .PolicyDocument.Statement[]
    | select(.Sid == "ReadSourceQueue")
  ]
  | length == 1
' evidence/policy-investigation.json
```

Expected:

```text
true
```

### Step 5 — Confirm Missing Target Access

```bash
jq -e '
  [
    .PolicyDocument.Statement[]
    | select(.Sid == "SendToTargetQueue")
  ]
  | length == 0
' evidence/policy-investigation.json
```

Expected:

```text
true
```

### Step 6 — Simulate Target Permission

```bash
aws iam simulate-principal-policy \
  --policy-source-arn "$ROLE_ARN" \
  --action-names sqs:SendMessage \
  --resource-arns "$TARGET_ARN" \
  --region "$AWS_REGION" \
  > evidence/iam-simulation-fault.json
```

Inspect:

```bash
jq '.EvaluationResults[] | {
  EvalActionName,
  EvalResourceName,
  EvalDecision
}' evidence/iam-simulation-fault.json
```

Expected identity-policy simulation result:

```text
implicitDeny
```

A policy simulation is diagnostic evidence, not a substitute for testing actual AWS authorization.

### Root Cause Summary

| Component | Finding |
|---|---|
| Source queue | Available |
| Pipe source ARN | Correct |
| Target queue | Available |
| Pipe target ARN | Correct |
| Execution role | Exists |
| Trust policy | Correct |
| Source IAM permissions | Present |
| Target IAM permission | Missing |
| Expected authorization result | Denied |
| Root cause | Incorrect execution-role policy |

### Five Whys

**Why 1 — Why didn't ORD-10002 reach the target queue?**

The EventBridge Pipe could not complete target delivery.

**Why 2 — Why did target delivery fail?**

The execution role lacked `sqs:SendMessage`.

**Why 3 — Why was the permission missing?**

The `SendToTargetQueue` statement was removed during the simulated IAM policy deployment.

**Why 4 — Why didn't source permissions resolve the failure?**

Source permissions authorize message retrieval and deletion. Target delivery requires a separate permission.

**Why 5 — How can this be prevented?**

Manage IAM policies through infrastructure as code, validate permission changes, monitor target-stage failures, and perform end-to-end delivery tests.

### Root Cause Diagram

```text
IAM Policy Updated
       |
       v
SendToTargetQueue Removed
       |
       v
Pipe Reads Source Message
       |
       v
Target SendMessage Attempt
       |
       X
Authorization Denied
       |
       v
Target Stage Failure
       |
       v
Message Retry / DLQ
```

---

## 24. Remediation — Restore Target Permission

### Step 1 — Restore Healthy IAM Policy

```bash
aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  --policy-document file://policy-healthy.json
```

### Step 2 — Retrieve Restored Policy

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/policy-restored.json
```

### Step 3 — Verify Target Authorization

```bash
jq -e \
  --arg target "$TARGET_ARN" '
  [
    .PolicyDocument.Statement[]
    | select(
        .Sid == "SendToTargetQueue"
        and .Effect == "Allow"
        and .Action == "sqs:SendMessage"
        and .Resource == $target
      )
  ]
  | length == 1
' evidence/policy-restored.json
```

Expected:

```text
true
```

### Step 4 — Simulate Restored Permission

```bash
aws iam simulate-principal-policy \
  --policy-source-arn "$ROLE_ARN" \
  --action-names sqs:SendMessage \
  --resource-arns "$TARGET_ARN" \
  --region "$AWS_REGION" \
  > evidence/iam-simulation-restored.json
```

Inspect:

```bash
jq '.EvaluationResults[] | {
  EvalActionName,
  EvalDecision
}' evidence/iam-simulation-restored.json
```

Expected:

```text
allowed
```

### Step 5 — Inspect Pipe State

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION" \
  > evidence/pipe-before-restart.json
```

```bash
jq '{
  CurrentState,
  DesiredState,
  StateReason
}' evidence/pipe-before-restart.json
```

### Step 6 — Restart If Necessary

If the Pipe is stopped, restart it after resolving the permission failure:

```bash
aws pipes start-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION"
```

If the Pipe is already `RUNNING`, no restart is required.

If the Pipe is transitioning, wait for the transition to finish before making another state change.

### Step 7 — Verify Running State

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION" \
  > evidence/pipe-restored.json
```

```bash
jq -e '.CurrentState == "RUNNING"' \
  evidence/pipe-restored.json
```

Expected after recovery:

```text
true
```

### Remediation Result

```text
Execution Role Policy Restored
       |
       v
sqs:SendMessage Allowed
       |
       v
EventBridge Pipe
       |
       v
Target Queue Authorized
       |
       v
Message Delivery Restored
```

Allow IAM changes to propagate before performing final verification.

---

## 25. Recovery Verification — ORD-10003

### Step 1 — Create Recovery Order

```bash
cat > recovery-order.json <<'EOF'
{
  "order_id": "ORD-10003",
  "phase": "RECOVERY",
  "status": "CREATED"
}
EOF
```

### Step 2 — Publish to Source Queue

```bash
aws sqs send-message \
  --queue-url "$SOURCE_URL" \
  --message-body file://recovery-order.json \
  --region "$AWS_REGION" \
  > evidence/recovery-send.json
```

### Step 3 — Verify Publication

```bash
jq -e '.MessageId != null' \
  evidence/recovery-send.json
```

Expected:

```text
true
```

### Step 4 — Receive from Target Queue

```bash
aws sqs receive-message \
  --queue-url "$TARGET_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/recovery-target-receive.json
```

### Step 5 — Verify ORD-10003

```bash
jq -e '
  [
    .Messages[]?
    | select(.Body | contains("ORD-10003"))
  ]
  | length > 0
' evidence/recovery-target-receive.json
```

Expected:

```text
true
```

Repeat the receive operation if necessary.

### Step 6 — Retrieve Verified Receipt Handle

```bash
export RECOVERY_RECEIPT=$(jq -r '
  .Messages[]?
  | select(.Body | contains("ORD-10003"))
  | .ReceiptHandle
' evidence/recovery-target-receive.json)
```

### Step 7 — Validate Receipt Handle

```bash
test -n "$RECOVERY_RECEIPT" || {
  echo "Recovery not verified."
  exit 1
}
```

### Step 8 — Delete Verified Target Message

```bash
aws sqs delete-message \
  --queue-url "$TARGET_URL" \
  --receipt-handle "$RECOVERY_RECEIPT" \
  --region "$AWS_REGION"
```

### Step 9 — Verify Pipe Health

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION" \
  > evidence/pipe-recovery-final.json
```

```bash
jq -e '.CurrentState == "RUNNING"' \
  evidence/pipe-recovery-final.json
```

Expected:

```text
true
```

### Verification Matrix

| Component | Baseline | Fault | Recovery |
|---|---|---|---|
| Source queue | Healthy | Healthy | Healthy |
| Target queue | Healthy | Available | Healthy |
| Pipe configuration | Correct | Correct | Correct |
| Source IAM access | Present | Present | Present |
| Target IAM access | Present | Missing | Restored |
| Test message | ORD-10001 | ORD-10002 | ORD-10003 |
| Delivery | Verified | Failed | Verified |
| Pipe state | RUNNING | May stop | RUNNING |
| Failure handling | Normal | Retry/DLQ possible | Normal |

### Recovery Note

Restoring the IAM permission does not automatically replay a message already moved to the source DLQ.

Failed messages must be investigated separately.

---

## 26. Failed Message Recovery and Idempotency

### Recovery Scenario

ORD-10002 may be:

- Still available in the source queue.
- Temporarily invisible.
- Successfully processed after an authorization retry.
- Moved to the source DLQ.

Do not republish the order until its processing status is confirmed.

### Step 1 — Inspect Saved Fault Payload

```bash
cat evidence/fault-original-body.json
```

Use this command only if the file was populated from a verified DLQ message.

### Step 2 — Confirm Recovery Is Needed

Review the target queue, source DLQ, logs, and any downstream business records.

Avoid duplicate processing.

### Step 3 — Republish Verified Failed Order

If the original message is confirmed to be in the DLQ and recovery is authorized:

```bash
aws sqs send-message \
  --queue-url "$SOURCE_URL" \
  --message-body file://evidence/fault-original-body.json \
  --region "$AWS_REGION" \
  > evidence/fault-recovery-send.json
```

### Step 4 — Verify Recovered Order

```bash
aws sqs receive-message \
  --queue-url "$TARGET_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-recovery-target.json
```

```bash
jq -e '
  [
    .Messages[]?
    | select(.Body | contains("ORD-10002"))
  ]
  | length > 0
' evidence/fault-recovery-target.json
```

Expected after successful recovery:

```text
true
```

### Step 5 — Preserve Recovery Evidence

```bash
jq '.Messages[]?' \
  evidence/fault-recovery-target.json
```

After successful recovery, remove the original failed DLQ message only when the correct receipt handle is available and the recovery outcome is confirmed.

### Idempotency

An order-processing application should prevent repeated deliveries from causing duplicate business operations.

Example:

```text
Order ID: ORD-10002

First Successful Processing:
Fulfillment Created

Duplicate Processing Attempt:
Order Already Exists

Result:
No Duplicate Fulfillment
```

A republished SQS message receives a new SQS message ID.

Use the business order ID as a stable correlation key.

---

## 27. Cloud Security Engineering Considerations

### Least-Privilege IAM

The Pipe execution role should allow only the operations required by the source and target.

Avoid unrestricted policies such as:

```json
{
  "Effect": "Allow",
  "Action": "sqs:*",
  "Resource": "*"
}
```

### Service Trust

The execution role should trust:

```text
pipes.amazonaws.com
```

Use supported source restrictions when appropriate.

### Source Permissions

Grant only the required source queue operations.

### Target Permissions

Grant `sqs:SendMessage` only to the intended destination queue.

### IAM Change Management

Before changing IAM policies:

1. Review policy differences.
2. Validate expected permissions.
3. Test the new policy.
4. Apply changes through controlled deployment.
5. Monitor EventBridge Pipes.
6. Perform an end-to-end smoke test.

### CloudTrail

Use CloudTrail to investigate IAM role and policy modifications.

### Encryption

For production workloads, consider customer-managed KMS keys and the permissions required for encrypted queues.

### Monitoring

Monitor:

```text
ExecutionFailed
TargetStageFailed
SQS Queue Backlog
SQS DLQ Depth
ApproximateAgeOfOldestMessage
```

### Infrastructure as Code

Manage the Pipe, queues, IAM role, logging, and DLQ configuration using Terraform or another approved infrastructure-as-code system.

### Additional Failure Scenarios

| Failure | Investigation |
|---|---|
| Pipe fails to start | Role trust and StateReason |
| Source messages not consumed | SQS source permissions |
| Target delivery fails | `sqs:SendMessage` |
| Source messages repeatedly retried | Target/enrichment failure |
| Pipe stops automatically | Repeated errors and StateReason |
| DLQ receives messages | Redrive policy and failed processing |
| CloudWatch logs absent | Log configuration and permissions |
| KMS authorization failure | IAM and KMS key policy |
| Target queue unavailable | Queue ARN and resource state |
| Unexpected duplicates | Retry behavior and idempotency |

### Security Lesson

A small IAM change can interrupt a functioning event-driven application without changing the application code or Pipe configuration.

---

## 28. Cost Management and Comprehensive Cleanup

### Cost Considerations

| Resource | Possible Charges |
|---|---|
| EventBridge Pipes | Applicable processing usage |
| Source SQS queue | Requests and storage |
| Target SQS queue | Requests and storage |
| Source DLQ | Requests and storage |
| CloudWatch Logs | Ingestion and retention |
| CloudWatch Metrics | Applicable monitoring |
| IAM | No separate IAM role charge |

This lab does not require EC2, NAT gateways, or Lambda.

### Save Environment Variables

```bash
cat > lab10-resources.env <<EOF
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export ACCOUNT_ID="$ACCOUNT_ID"
export PIPE_NAME="$PIPE_NAME"
export PIPE_ARN="$PIPE_ARN"
export SOURCE_QUEUE="$SOURCE_QUEUE"
export SOURCE_ARN="$SOURCE_ARN"
export SOURCE_URL="$SOURCE_URL"
export TARGET_QUEUE="$TARGET_QUEUE"
export TARGET_ARN="$TARGET_ARN"
export TARGET_URL="$TARGET_URL"
export DLQ_NAME="$DLQ_NAME"
export DLQ_ARN="$DLQ_ARN"
export DLQ_URL="$DLQ_URL"
export ROLE_NAME="$ROLE_NAME"
export ROLE_ARN="$ROLE_ARN"
export POLICY_NAME="$POLICY_NAME"
export LOG_GROUP="$LOG_GROUP"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab10-resources.env
```

Restore variables in a later WSL2 session:

```bash
source lab10-resources.env
```

### Cleanup Step 1 — Verify Resource Ownership

```bash
aws iam list-role-tags \
  --role-name "$ROLE_NAME"
```

```bash
aws sqs list-queue-tags \
  --queue-url "$SOURCE_URL" \
  --region "$AWS_REGION"
```

```bash
aws sqs list-queue-tags \
  --queue-url "$TARGET_URL" \
  --region "$AWS_REGION"
```

```bash
aws sqs list-queue-tags \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

Confirm that the resources belong to Lab 10.

### Cleanup Step 2 — Preserve DLQ Evidence

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-system-attribute-names All \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/dlq-final-receive.json
```

Inspect:

```bash
jq '.Messages[]?' \
  evidence/dlq-final-receive.json
```

Preserve or recover required failed messages before deleting the DLQ.

### Cleanup Step 3 — Inspect Final Pipe Configuration

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION" \
  > evidence/pipe-final.json
```

### Cleanup Step 4 — Delete EventBridge Pipe

```bash
aws pipes delete-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION" \
  > evidence/pipe-deleted.json
```

### Cleanup Step 5 — Verify Pipe Deletion

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION"
```

Expected after asynchronous deletion completes:

```text
ResourceNotFoundException
```

Do not delete the execution role or queues until Pipe deletion is complete.

### Cleanup Step 6 — Delete Inline IAM Policy

```bash
aws iam delete-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME"
```

### Cleanup Step 7 — Delete Execution Role

```bash
aws iam delete-role \
  --role-name "$ROLE_NAME"
```

### Cleanup Step 8 — Delete Source Queue

```bash
aws sqs delete-queue \
  --queue-url "$SOURCE_URL" \
  --region "$AWS_REGION"
```

### Cleanup Step 9 — Delete Target Queue

```bash
aws sqs delete-queue \
  --queue-url "$TARGET_URL" \
  --region "$AWS_REGION"
```

### Cleanup Step 10 — Delete Source DLQ

Only after preserving or recovering required messages:

```bash
aws sqs delete-queue \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

### Cleanup Step 11 — Delete CloudWatch Log Group

```bash
aws logs delete-log-group \
  --log-group-name "$LOG_GROUP" \
  --region "$AWS_REGION"
```

### Cleanup Step 12 — Verify Deletion

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --region "$AWS_REGION"
```

```bash
aws iam get-role \
  --role-name "$ROLE_NAME"
```

```bash
aws sqs get-queue-url \
  --queue-name "$SOURCE_QUEUE" \
  --region "$AWS_REGION"
```

```bash
aws sqs get-queue-url \
  --queue-name "$TARGET_QUEUE" \
  --region "$AWS_REGION"
```

```bash
aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --region "$AWS_REGION"
```

Expected: resource-not-found responses after deletion completes.

### Cleanup Summary

| Resource | Expected State |
|---|---|
| EventBridge Pipe | Deleted |
| Source SQS queue | Deleted |
| Target SQS queue | Deleted |
| Source DLQ | Deleted |
| Execution IAM role | Deleted |
| Inline IAM policy | Deleted |
| CloudWatch log group | Deleted |
| Local sanitized evidence | Retained privately |

---

## 29. Interview Preparation

### Interview Questions and Answers

**Q1. What is Amazon EventBridge Pipes?**

A managed integration service that connects supported event sources to targets, with optional filtering, transformation, and enrichment.

**Q2. What is the difference between EventBridge Pipes and EventBridge Rules?**

Pipes connects a supported source directly to a target and can poll sources such as SQS. Rules match events on event buses or schedules.

**Q3. What IAM principal does EventBridge Pipes use?**

`pipes.amazonaws.com`.

**Q4. What IAM permissions are required for an SQS source?**

`sqs:ReceiveMessage`, `sqs:DeleteMessage`, and `sqs:GetQueueAttributes`.

**Q5. What permission is required for an SQS target?**

`sqs:SendMessage`.

**Q6. Why did ORD-10002 fail?**

The Pipe execution role did not have permission to send messages to the target SQS queue.

**Q7. Why were source permissions insufficient?**

Reading from a queue and writing to another queue are separate IAM-authorized operations.

**Q8. What happens when target processing fails?**

The source message may become eligible for retry, depending on the failure and the Pipe's processing behavior.

**Q9. How does the source SQS DLQ work?**

The source queue's redrive policy sends repeatedly unsuccessful messages to the configured DLQ after the receive-count conditions are met.

**Q10. What is `maxReceiveCount`?**

The SQS redrive configuration value controlling how many receives are allowed before a message is moved to the DLQ.

**Q11. What is visibility timeout?**

The period when a received SQS message is temporarily hidden from other consumers.

**Q12. Which metric helps identify target-stage failures?**

`TargetStageFailed`.

**Q13. What is `ExecutionFailed`?**

A CloudWatch Pipes metric that tracks failed pipe executions.

**Q14. Why might a Pipe stop automatically?**

Persistent customer configuration or authorization errors can cause the Pipe to stop.

**Q15. What is `StateReason`?**

A field describing the reason associated with the Pipe's current state.

**Q16. How do you inspect the Pipe configuration?**

Use `aws pipes describe-pipe`.

**Q17. How do you inspect the execution role's inline policy?**

Use `aws iam get-role-policy`.

**Q18. How do you troubleshoot missing target delivery?**

Check source messages, Pipe configuration, target ARN, execution role permissions, logs, metrics, and queue behavior.

**Q19. What is the difference between a Pipe execution role and a classic EventBridge rule's SQS resource-policy requirement?**

Pipes uses its execution role for the target operation. Classic EventBridge rule delivery to SQS commonly depends on the SQS queue authorizing the EventBridge service.

**Q20. Why is idempotency important?**

SQS standard queues and retry workflows can result in duplicate deliveries.

**Q21. What happens after restoring a missing target permission?**

New processing attempts can succeed, but messages already in the DLQ require separate recovery.

**Q22. Why should IAM policies be managed through Terraform?**

To maintain version-controlled, repeatable, auditable infrastructure configurations.

**Q23. How can CloudTrail help?**

It can help investigate IAM role and policy modification events.

**Q24. What should you investigate if the Pipe is RUNNING but no messages are delivered?**

Inspect the source queue, target configuration, execution permissions, logging, filtering, and failure metrics.

**Q25. How would you explain this incident in a Cloud Security Engineering interview?**

I built an event-driven AWS architecture using Amazon EventBridge Pipes, a source SQS queue, a target SQS queue, a source DLQ, and a dedicated IAM execution role.

I configured CloudWatch execution logging and verified successful message delivery using ORD-10001.

Next, I deliberately removed the `sqs:SendMessage` permission from the Pipe execution role.

The source queue remained healthy, but the Pipe could not complete delivery to its target.

I investigated the IAM policy, Pipe configuration, CloudWatch logs, target-stage failure metrics, and source queue retry behavior.

I identified the missing target permission as the root cause.

After restoring the correct IAM policy, I verified that the Pipe was running and successfully delivered ORD-10003.

This exercise demonstrated EventBridge Pipes troubleshooting, IAM least privilege, SQS messaging, retry handling, production incident investigation, and cloud security engineering.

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
│   └── README.md
│
├── 09-eventbridge-cross-account-event-failure/
│   └── README.md
│
└── 10-eventbridge-pipes-processing-failure/
    │
    ├── README.md
    ├── .gitignore
    ├── baseline-order.json
    ├── fault-order.json
    ├── recovery-order.json
    ├── role-trust.json
    ├── policy-healthy.json
    ├── policy-faulty.json
    ├── source-redrive.json
    ├── source-attributes.json
    ├── pipe-source-parameters.json
    ├── pipe-log-configuration.json
    ├── lab10-resources.env
    │
    └── evidence/
        ├── source-created.json
        ├── target-created.json
        ├── dlq-created.json
        ├── source-baseline.json
        ├── target-baseline.json
        ├── dlq-baseline.json
        ├── source-config.json
        ├── role-created.json
        ├── role-policy-baseline.json
        ├── role-trust-baseline.json
        ├── log-group-baseline.json
        ├── pipe-created.json
        ├── pipe-baseline.json
        ├── pipe-state.json
        ├── baseline-send.json
        ├── baseline-target-receive.json
        ├── policy-before-fault.json
        ├── policy-after-fault.json
        ├── fault-start.txt
        ├── fault-send.json
        ├── fault-target-receive.json
        ├── pipe-during-fault.json
        ├── pipe-fault-logs.json
        ├── log-streams.json
        ├── metric-EventCount.json
        ├── metric-ExecutionFailed.json
        ├── metric-TargetStageFailed.json
        ├── metric-TargetStagePartiallyFailed.json
        ├── source-during-fault.json
        ├── dlq-during-fault.json
        ├── fault-dlq-receive.json
        ├── fault-original-body.json
        ├── pipe-investigation.json
        ├── role-investigation.json
        ├── policy-investigation.json
        ├── iam-simulation-fault.json
        ├── policy-restored.json
        ├── iam-simulation-restored.json
        ├── pipe-before-restart.json
        ├── pipe-restored.json
        ├── recovery-send.json
        ├── recovery-target-receive.json
        ├── pipe-recovery-final.json
        ├── fault-recovery-send.json
        ├── fault-recovery-target.json
        ├── dlq-final-receive.json
        ├── pipe-final.json
        └── pipe-deleted.json
```

### Recommended Public GitHub Structure

```text
10-eventbridge-pipes-processing-failure/
├── README.md
├── .gitignore
├── baseline-order.json
├── fault-order.json
└── recovery-order.json
```

Generated account-specific IAM configurations, environment variables, and private investigation evidence are excluded from public Git by default.

The README contains the commands needed to recreate the environment.

### Skills Demonstrated

- Amazon EventBridge Pipes.
- Amazon SQS source and target integration.
- Event-driven architecture.
- IAM execution roles.
- IAM trust policies.
- Least-privilege policies.
- `pipes.amazonaws.com`.
- `sqs:ReceiveMessage`.
- `sqs:DeleteMessage`.
- `sqs:SendMessage`.
- CloudWatch execution logging.
- CloudWatch metrics.
- SQS visibility timeout.
- Dead-letter queues.
- SQS redrive policies.
- Source message retries.
- Target-stage troubleshooting.
- AWS CLI v2.
- Bash and jq.
- Controlled IAM fault injection.
- IAM policy simulation.
- Root cause analysis.
- Incident remediation.
- Message recovery.
- Idempotent application design.
- Cloud Security Engineering.
- Production reliability engineering.
- Comprehensive AWS cleanup.

### Lessons Learned

This lab demonstrates that successful source-message ingestion does not guarantee successful target delivery.

We created an SQS-to-SQS EventBridge Pipe with a dedicated IAM role, configured a source DLQ, and enabled CloudWatch logging.

We first confirmed healthy processing using ORD-10001.

Next, we removed the target `sqs:SendMessage` permission from the execution role.

The source queue remained available and the source access policy remained present, but the target operation became unauthorized.

We investigated the IAM configuration, Pipe state, CloudWatch execution logs, metrics, and source retry behavior.

We restored the missing permission and verified recovery using ORD-10003.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-EB-010 |
| Scenario | EventBridge Pipes Processing Failure |
| AWS Account | Single account |
| Source Queue | eb-lab10-source-queue |
| Target Queue | eb-lab10-target-queue |
| Source DLQ | eb-lab10-source-dlq |
| EventBridge Pipe | eb-lab10-order-pipe |
| Execution Role | eb-lab10-pipe-execution-role |
| Baseline Event | ORD-10001 |
| Baseline Result | Target delivery verified |
| Fault Injection | Removed `sqs:SendMessage` |
| Fault Event | ORD-10002 |
| Root Cause | Missing target IAM permission |
| Remediation | Restore `sqs:SendMessage` |
| Recovery Event | ORD-10003 |
| Recovery Result | Target delivery verified |
| Monitoring | CloudWatch logs and metrics |
| Security | Least privilege reviewed |
| DLQ | Configured and investigated |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon EventBridge Pipes is an important AWS service for connecting event-driven systems.

However, message delivery depends on correct source access, target access, execution role configuration, and failure-handling behavior.

A Pipe may successfully retrieve source messages while being unable to send them to its target.

Cloud Engineers and Cloud Security Engineers must understand how to separate source-stage failures from target-stage failures.

They should also know how to investigate IAM permission changes, CloudWatch logs, SQS retry behavior, and DLQ accumulation.

**Key Takeaway:** When an SQS-to-SQS EventBridge Pipe fails to deliver messages, verify both the source queue permissions and the execution role's `sqs:SendMessage` permission on the target queue.

---

## Official AWS Documentation

- [Amazon EventBridge Pipes Overview](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes.html)
- [Using Amazon SQS as a Pipes Source](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-sqs.html)
- [EventBridge Pipes Execution Role Permissions](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-permissions.html)
- [EventBridge Pipes Error Handling](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-error-troubleshooting.html)
- [EventBridge Pipes Execution Logging](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-logs.html)
- [EventBridge Pipes Monitoring](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-monitoring.html)
- [AWS CLI — CreatePipe](https://docs.aws.amazon.com/cli/latest/reference/pipes/create-pipe.html)
- [AWS CLI — DescribePipe](https://docs.aws.amazon.com/cli/latest/reference/pipes/describe-pipe.html)
- [AWS CLI — StartPipe](https://docs.aws.amazon.com/cli/latest/reference/pipes/start-pipe.html)
- [AWS CLI — DeletePipe](https://docs.aws.amazon.com/cli/latest/reference/pipes/delete-pipe.html)
- [Amazon SQS Dead-Letter Queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)
- [AWS EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)