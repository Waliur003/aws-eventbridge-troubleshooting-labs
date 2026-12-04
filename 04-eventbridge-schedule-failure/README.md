# Lab 04 — Amazon EventBridge Schedule Failure

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to investigate and resolve an Amazon EventBridge Scheduler failure caused by a missing IAM execution-role permission.

Amazon EventBridge Scheduler is a managed AWS service used to run scheduled tasks without managing servers.

Cloud Engineers use EventBridge Scheduler for infrastructure automation, periodic maintenance, application workflows, reporting, security operations, and scheduled AWS resource management.

However, a schedule can remain enabled and correctly configured while failing to invoke its target.

Common causes include:

- Disabled schedules.
- Incorrect cron or rate expressions.
- Wrong time zones.
- Incorrect target ARNs.
- Missing IAM execution-role permissions.
- Incorrect IAM trust policies.
- Missing AWS KMS permissions.
- Target service errors.
- Invalid target input.
- Retry and dead-letter queue misconfiguration.

In this lab, we create a recurring EventBridge Scheduler schedule that sends operational events to an Amazon SQS queue.

We configure an IAM execution role, verify successful message delivery, and create a diagnostic dead-letter queue (DLQ).

Next, we deliberately remove the execution role's `sqs:SendMessage` permission for the target queue while preserving its permission to write to the DLQ.

The schedule remains enabled, but its target invocation fails.

We investigate the IAM policy, Scheduler configuration, CloudWatch metrics, and DLQ error information.

Finally, we restore the permission, verify successful schedule execution, and clean up the temporary AWS resources.

**Primary Learning Outcome:** Learn how to diagnose EventBridge Scheduler target failures by separating schedule configuration, execution-role authorization, target availability, and DLQ delivery.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-EB-004 |
| Lab Name | EventBridge Schedule Failure |
| Difficulty | Intermediate–Advanced |
| Primary Service | Amazon EventBridge Scheduler |
| Destination | Amazon SQS |
| Supporting Services | AWS IAM, AWS STS |
| Monitoring | Amazon CloudWatch |
| AWS Region | `us-east-1` |
| Environment | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| Schedule | `eb-lab04-operations-schedule` |
| Schedule Group | `default` |
| Schedule Expression | `rate(1 minute)` |
| Time Zone | UTC |
| Flexible Time Window | OFF |
| Target Queue | `eb-lab04-operations-queue` |
| Diagnostic DLQ | `eb-lab04-scheduler-dlq` |
| Execution Role | `eb-lab04-scheduler-execution-role` |
| Inline Policy | `EBLab04SchedulerAccess` |
| Baseline Event | SCH-4001 |
| Fault Event | SCH-4002 |
| Recovery Event | SCH-4003 |
| Fault Injection | Remove target queue permission |
| Root Cause | Missing `sqs:SendMessage` permission |
| Remediation | Restore execution-role policy |
| Verification | SQS receipt and Scheduler configuration |
| Project Tag | `EventBridge-Troubleshooting-Lab04` |
| Cleanup | Delete schedule, queues, and IAM role |

### Incident Classification

**Category:** Scheduled Automation Failure

**Failure Type:** IAM Target Authorization

**Affected Component:** Scheduler Execution Role

**Business Impact:** Scheduled tasks fail to reach their intended SQS destination.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon EventBridge Scheduler.
2. Scheduler architecture.
3. Schedule groups.
4. Rate expressions.
5. Cron expressions.
6. One-time schedules.
7. Time zone configuration.
8. Flexible time windows.
9. Schedule states.
10. Scheduler execution roles.
11. IAM trust policies.
12. IAM inline policies.
13. Scheduler service principals.
14. SQS target permissions.
15. `sqs:SendMessage`.
16. Scheduler target configuration.
17. Target retry policies.
18. Scheduler dead-letter queues.
19. Failed invocation diagnostics.
20. CloudWatch Scheduler metrics.
21. IAM permission troubleshooting.
22. Controlled fault injection.
23. AWS CLI administration.
24. Linux Bash.
25. jq JSON processing.
26. Root cause analysis.
27. Five Whys methodology.
28. Production remediation.
29. Cloud Security Engineering.
30. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

A company operates a cloud-based application that performs scheduled operational checks.

EventBridge Scheduler sends messages to an SQS queue every minute.

A worker processes those messages and performs the required tasks.

### Normal Operation

The schedule invokes the SQS target using a dedicated IAM execution role.

The role allows Scheduler to call `sqs:SendMessage`.

### Production Incident

An IAM policy update accidentally removes the execution role's permission to send messages to the main SQS queue.

The schedule remains enabled.

Its rate expression remains valid.

The queue still exists.

However, target invocation fails because of missing permissions.

### Symptoms

- Schedule state is ENABLED.
- Schedule expression is valid.
- Target ARN is correct.
- Target queue exists.
- Execution role trust policy is correct.
- `sqs:SendMessage` on the target queue is missing.
- Scheduled messages do not arrive.
- Scheduler may record target errors.
- The diagnostic DLQ can preserve failed invocation information.

### Potential Business Impact

- Missed scheduled operations.
- Delayed maintenance.
- Interrupted reporting workflows.
- Failed security automation.
- Delayed batch processing.
- Increased operational incidents.

### Incident Objective

Identify the missing IAM permission, restore it with least privilege, and verify successful scheduled message delivery.

---

## 04. AWS Architecture

### Healthy Architecture

```text
              EventBridge Scheduler
                       |
                       v
                 rate(1 minute)
                       |
                       v
                 Execution Role
                       |
                       v
                sqs:SendMessage
                    ALLOWED
                       |
                       v
                  SQS Target
                       |
                       v
              SCH-4001 Received
```

### Faulty Architecture

```text
              EventBridge Scheduler
                       |
                       v
                Schedule ENABLED
                       |
                       v
                 Execution Role
                       |
                       X
                sqs:SendMessage
                    MISSING
                       |
                       X
               Target Invocation
                       |
                       v
                 Scheduler DLQ
                       |
                       v
               Failure Diagnostics
```

### Recovery Architecture

```text
              EventBridge Scheduler
                       |
                       v
                 Execution Role
                       |
                       v
             Permission Restored
                       |
                       v
                 SQS Target
                       |
                       v
              SCH-4003 Received
```

### AWS Components

| Component | Purpose |
|---|---|
| EventBridge Scheduler | Executes scheduled tasks |
| Schedule | Defines timing and target |
| Default Schedule Group | Organizes schedules |
| Execution Role | Grants target invocation permissions |
| IAM Trust Policy | Allows Scheduler to assume the role |
| Main SQS Queue | Receives scheduled messages |
| Diagnostic DLQ | Stores failed invocation diagnostics |
| CloudWatch | Monitors schedule activity |
| AWS STS | Identifies the AWS caller |
| AWS CLI | Configures and investigates resources |
| Bash | Executes troubleshooting procedures |
| jq | Processes JSON configuration |

---

## 05. Understanding EventBridge Scheduler

Amazon EventBridge Scheduler runs tasks at specified times or intervals.

### Main Features

- Recurring schedules.
- One-time schedules.
- Time zone support.
- Flexible time windows.
- Target execution roles.
- Retry policies.
- Dead-letter queues.
- Integration with AWS services.

### Schedule Expressions

| Expression | Example | Purpose |
|---|---|---|
| Rate | `rate(1 minute)` | Recurring interval |
| Cron | `cron(0 9 * * ? *)` | Scheduled calendar execution |
| At | `at(2027-01-15T12:00:00)` | One-time execution |

### Lab Expression

```text
rate(1 minute)
```

This creates a recurring schedule for controlled testing.

### Scheduling Precision

Scheduler provides 60-second scheduling precision. A schedule configured without a flexible time window is not guaranteed to invoke at an exact second.

### Schedule States

| State | Meaning |
|---|---|
| ENABLED | Eligible for scheduled invocation |
| DISABLED | Does not initiate new scheduled invocations |

An enabled schedule can still fail to deliver events when its execution role is incorrectly configured.

---

## 06. EventBridge Scheduler vs. EventBridge Rules

Although the services are related, EventBridge Scheduler and event-pattern rules have different operational models.

| EventBridge Rules | EventBridge Scheduler |
|---|---|
| Event routing based on patterns | Time-based task execution |
| Event buses and rules | Schedules and schedule groups |
| Service principal `events.amazonaws.com` | Service principal `scheduler.amazonaws.com` |
| AWS/Events metrics | AWS/Scheduler metrics |
| Different target authorization requirements | IAM execution role required |
| Event matching investigation | Scheduling and target invocation investigation |

### Important Lesson

Do not troubleshoot an EventBridge Scheduler schedule as though it were an EventBridge event-pattern rule.

Use the Scheduler API, execution-role permissions, and Scheduler-specific monitoring.

---

## 07. Understanding Scheduler Execution Roles

EventBridge Scheduler uses an IAM execution role to call target services.

### Authorization Workflow

```text
EventBridge Scheduler
         |
         v
Assume IAM Execution Role
         |
         v
Evaluate IAM Permissions
         |
         v
Invoke AWS Target
```

### Trust Policy

The role must trust:

```text
scheduler.amazonaws.com
```

### Required Permission for This Lab

```text
sqs:SendMessage
```

The execution role must have permission for the target queue.

It also needs permission for the diagnostic DLQ when that feature is configured.

### Important Security Difference

An IAM trust policy determines who can assume a role.

An IAM permissions policy determines what the assumed role can do.

A correct trust policy does not guarantee that the role can invoke the target.

---

## 08. Understanding Scheduler Dead-Letter Queues

A Scheduler DLQ is an Amazon SQS Standard queue used to retain diagnostic information when Scheduler cannot deliver an invocation successfully after applicable retry handling.

### DLQ Architecture

```text
Scheduled Invocation
         |
         v
Target API Call
         |
    +----+----+
    |         |
 Success    Failure
    |         |
    v         v
 Target    Retry Handling
              |
              v
         Scheduler DLQ
              |
              v
       Failure Investigation
```

### Why Use a DLQ?

- Preserve failed invocation details.
- Investigate authorization failures.
- Identify target service responses.
- Support incident analysis.
- Support controlled recovery.

### Important Distinction

The Scheduler DLQ is configured through:

```text
Target.DeadLetterConfig
```

It is not the same as an SQS redrive policy.

### DLQ Permission

The Scheduler execution role requires `sqs:SendMessage` on the DLQ.

This lab deliberately preserves that permission while removing permission for the main queue.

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

scheduler:CreateSchedule
scheduler:GetSchedule
scheduler:UpdateSchedule
scheduler:DeleteSchedule

iam:CreateRole
iam:GetRole
iam:PassRole
iam:PutRolePolicy
iam:GetRolePolicy
iam:DeleteRolePolicy
iam:DeleteRole
iam:ListRoleTags

sqs:CreateQueue
sqs:GetQueueUrl
sqs:GetQueueAttributes
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:ListQueueTags
sqs:DeleteQueue

cloudwatch:GetMetricStatistics
cloudwatch:ListMetrics
```

These are relevant AWS operations, not a complete IAM policy.

### Safety Requirements

- Use dedicated Lab 04 resources.
- Do not modify production schedules.
- Do not remove permissions from shared IAM roles.
- Use fabricated operational events.
- Keep evidence out of Git.
- Disable the recurring schedule between phases.
- Preserve DLQ evidence before cleanup.
- Verify the resource names before deletion.

### Project Tag

```text
Project = EventBridge-Troubleshooting-Lab04
```

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-eventbridge-troubleshooting-labs

mkdir -p 04-eventbridge-schedule-failure

cd 04-eventbridge-schedule-failure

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

export SCHEDULE_NAME="eb-lab04-operations-schedule"
export SCHEDULE_GROUP="default"

export QUEUE_NAME="eb-lab04-operations-queue"
export DLQ_NAME="eb-lab04-scheduler-dlq"

export ROLE_NAME="eb-lab04-scheduler-execution-role"
export POLICY_NAME="EBLab04SchedulerAccess"

export PROJECT_TAG="EventBridge-Troubleshooting-Lab04"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"

export DLQ_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${DLQ_NAME}"

export ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/${ROLE_NAME}"

export SCHEDULE_ARN="arn:aws:scheduler:${AWS_REGION}:${ACCOUNT_ID}:schedule/${SCHEDULE_GROUP}/${SCHEDULE_NAME}"
```

### Step 5 — Verify Variables

```bash
echo "$AWS_REGION"
echo "$ACCOUNT_ID"
echo "$SCHEDULE_ARN"
echo "$QUEUE_ARN"
echo "$DLQ_ARN"
echo "$ROLE_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Private AWS evidence
evidence/

# Generated IAM policies
scheduler-policy-healthy.json
scheduler-policy-faulty.json

# Generated schedule targets
target-baseline.json
target-fault.json
target-recovery.json

# Local environment
lab04-resources.env
.env
.env.*

# Logs and credentials
*.log
*.pem
*.key
EOF
```

---

## 11. Verify Existing Resources

### Check Schedule

```bash
aws scheduler get-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --region "$AWS_REGION"
```

### Check Main Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

### Check DLQ

```bash
aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --region "$AWS_REGION"
```

### Check IAM Role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME"
```

### Expected Result

For a fresh lab, these should return resource-not-found responses.

If resources already exist, verify their ownership before proceeding.

---

## 12. Create the Main SQS Queue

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

### Expected Outcome

A dedicated SQS queue is available for scheduled operational events.

---

## 13. Create the Diagnostic DLQ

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

### Step 3 — Verify DLQ

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names QueueArn \
  --region "$AWS_REGION" \
  > evidence/dlq-baseline.json
```

### Step 4 — Validate ARN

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

The diagnostic SQS queue is ready to receive failed Scheduler invocations once the execution role and schedule are configured.

---

## 14. Create the Scheduler Execution Role

### Step 1 — Create Trust Policy

Create `scheduler-trust-policy.json`:

```bash
cat > scheduler-trust-policy.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "scheduler.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF
```

### Step 2 — Create IAM Role

```bash
aws iam create-role \
  --role-name "$ROLE_NAME" \
  --assume-role-policy-document file://scheduler-trust-policy.json \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  > evidence/role-created.json
```

### Step 3 — Verify Trust Policy

```bash
aws iam get-role \
  --role-name "$ROLE_NAME" \
  > evidence/role-baseline.json
```

```bash
jq '.Role.AssumeRolePolicyDocument' \
  evidence/role-baseline.json
```

### Step 4 — Create Healthy Permissions Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg dlq "$DLQ_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "SendScheduledEvents",
        Effect: "Allow",
        Action: "sqs:SendMessage",
        Resource: $queue
      },
      {
        Sid: "SendFailureDiagnostics",
        Effect: "Allow",
        Action: "sqs:SendMessage",
        Resource: $dlq
      }
    ]
  }' > scheduler-policy-healthy.json
```

### Step 5 — Attach Inline Policy

```bash
aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  --policy-document file://scheduler-policy-healthy.json
```

### Step 6 — Verify Permissions

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/role-policy-baseline.json
```

### Step 7 — Inspect

```bash
jq '.PolicyDocument' \
  evidence/role-policy-baseline.json
```

### IAM Permission Summary

| Permission | Purpose |
|---|---|
| sts:AssumeRole | Scheduler assumes execution role |
| sqs:SendMessage on main queue | Deliver scheduled events |
| sqs:SendMessage on DLQ | Preserve failed invocations |

### Security Finding

The execution role grants only the two SQS sending permissions needed for this lab.

---

## 15. Configure the Baseline Schedule Target

### Step 1 — Create Target Configuration

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg dlq "$DLQ_ARN" \
  --arg role "$ROLE_ARN" \
  '{
    Arn: $queue,
    RoleArn: $role,
    Input: ({
      event_id: "SCH-4001",
      task: "OPERATIONS_CHECK",
      phase: "BASELINE",
      scheduled_time: "<aws.scheduler.scheduled-time>"
    } | tojson),
    DeadLetterConfig: {
      Arn: $dlq
    },
    RetryPolicy: {
      MaximumRetryAttempts: 0,
      MaximumEventAgeInSeconds: 60
    }
  }' > target-baseline.json
```

### Step 2 — Validate JSON

```bash
jq . target-baseline.json
```

### Target Configuration

| Field | Purpose |
|---|---|
| Arn | Target SQS queue |
| RoleArn | Scheduler execution role |
| Input | Scheduled message body |
| DeadLetterConfig | Failure destination |
| RetryPolicy | Invocation retry handling |

### Retry Settings

```text
MaximumRetryAttempts = 0

MaximumEventAgeInSeconds = 60
```

These bounded settings are intended for controlled lab testing.

Production systems should choose retry and retention settings based on reliability requirements.

---

## 16. Create the Healthy Schedule

### Step 1 — Create Schedule

```bash
aws scheduler create-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --schedule-expression "rate(1 minute)" \
  --schedule-expression-timezone "UTC" \
  --flexible-time-window '{"Mode":"OFF"}' \
  --state ENABLED \
  --target file://target-baseline.json \
  --description "Lab 04 operations event schedule" \
  --region "$AWS_REGION" \
  > evidence/schedule-created.json
```

### Step 2 — Inspect Creation Result

```bash
jq . evidence/schedule-created.json
```

### Step 3 — Retrieve Schedule

```bash
aws scheduler get-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --region "$AWS_REGION" \
  > evidence/schedule-baseline.json
```

### Step 4 — Inspect Configuration

```bash
jq '{
  Name,
  GroupName,
  State,
  ScheduleExpression,
  ScheduleExpressionTimezone,
  FlexibleTimeWindow,
  Target
}' evidence/schedule-baseline.json
```

### Step 5 — Validate Schedule

```bash
jq -e \
  --arg queue "$QUEUE_ARN" \
  --arg role "$ROLE_ARN" \
  --arg dlq "$DLQ_ARN" '
  .State == "ENABLED"
  and .ScheduleExpression == "rate(1 minute)"
  and .Target.Arn == $queue
  and .Target.RoleArn == $role
  and .Target.DeadLetterConfig.Arn == $dlq
' evidence/schedule-baseline.json
```

Expected:

```text
true
```

### Important Note

Schedule creation success does not guarantee that the target invocation will succeed.

Actual SQS delivery must be verified independently.

---

## 17. Establish Healthy Baseline — SCH-4001

### Step 1 — Receive Scheduled Event

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/baseline-receive.json
```

Repeat the receive operation until a scheduled invocation occurs.

### Step 2 — Inspect Message

```bash
jq '.Messages[]?.Body | fromjson' \
  evidence/baseline-receive.json
```

An example message:

```json
{
  "event_id": "SCH-4001",
  "task": "OPERATIONS_CHECK",
  "phase": "BASELINE",
  "scheduled_time": "2026-12-04T19:30:00Z"
}
```

The timestamp is illustrative.

### Step 3 — Verify Baseline

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .event_id == "SCH-4001"
        and .phase == "BASELINE"
      )
  ]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

### Step 4 — Extract Receipt Handle

```bash
export BASELINE_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .event_id) == "SCH-4001"
    )
  | .ReceiptHandle
' evidence/baseline-receive.json)
```

### Step 5 — Delete Verified Message

```bash
test -n "$BASELINE_RECEIPT" || {
  echo "Baseline event not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$BASELINE_RECEIPT" \
  --region "$AWS_REGION"
```

### Step 6 — Disable the Schedule Between Tests

```bash
aws scheduler update-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --schedule-expression "rate(1 minute)" \
  --schedule-expression-timezone "UTC" \
  --flexible-time-window '{"Mode":"OFF"}' \
  --state DISABLED \
  --target file://target-baseline.json \
  --description "Lab 04 operations event schedule" \
  --region "$AWS_REGION" \
  > evidence/schedule-paused-before-fault.json
```

### Step 7 — Verify Pause

```bash
aws scheduler get-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --query '{State:State,ScheduleExpression:ScheduleExpression}' \
  --region "$AWS_REGION"
```

Expected:

```text
State = DISABLED
```

A previously initiated invocation can still complete while the state change propagates.

### Healthy Baseline Findings

| Component | Expected Result |
|---|---|
| Schedule | ENABLED during baseline |
| Rate expression | Correct |
| Target ARN | Correct |
| Execution role | Valid |
| Main queue permission | Present |
| DLQ permission | Present |
| SCH-4001 | Delivered |
| SQS receipt | Verified |

**Do not inject the fault until the healthy baseline succeeds.**

---

## 18. Fault Injection — Remove Target Queue Permission

### Objective

Remove the execution role's permission to send messages to the main SQS queue.

Preserve DLQ permission so failure details can still be recorded.

### Step 1 — Back Up Permissions

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/policy-before-fault.json
```

### Step 2 — Create Faulty Policy

```bash
jq -n \
  --arg dlq "$DLQ_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "SendFailureDiagnosticsOnly",
        Effect: "Allow",
        Action: "sqs:SendMessage",
        Resource: $dlq
      }
    ]
  }' > scheduler-policy-faulty.json
```

### Step 3 — Compare Policies

```bash
diff -u \
  scheduler-policy-healthy.json \
  scheduler-policy-faulty.json
```

### Step 4 — Apply Faulty Policy

```bash
aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  --policy-document file://scheduler-policy-faulty.json
```

### Step 5 — Retrieve Applied Permissions

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/policy-after-fault.json
```

### Step 6 — Verify Main Queue Permission Is Missing

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [
    .PolicyDocument.Statement[]
    | select(
        .Effect == "Allow"
        and .Action == "sqs:SendMessage"
        and .Resource == $queue
      )
  ]
  | length == 0
' evidence/policy-after-fault.json
```

Expected:

```text
true
```

### Step 7 — Verify DLQ Permission Remains

```bash
jq -e \
  --arg dlq "$DLQ_ARN" '
  [
    .PolicyDocument.Statement[]
    | select(
        .Effect == "Allow"
        and .Action == "sqs:SendMessage"
        and .Resource == $dlq
      )
  ]
  | length == 1
' evidence/policy-after-fault.json
```

Expected:

```text
true
```

### Fault Architecture

```text
EventBridge Scheduler
         |
         v
    Execution Role
         |
     +---+---+
     |       |
     X       v
 Main Queue  DLQ
 Permission  Permission
 Missing     Present
     |       |
     X       v
 Delivery    Diagnostics
 Failure
```

### Propagation Note

IAM policy changes can take time to become effective.

Verify the updated policy before performing the fault-phase test.

---

## 19. Reproduce the Failure — SCH-4002

### Step 1 — Create Fault Target

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg dlq "$DLQ_ARN" \
  --arg role "$ROLE_ARN" \
  '{
    Arn: $queue,
    RoleArn: $role,
    Input: ({
      event_id: "SCH-4002",
      task: "OPERATIONS_CHECK",
      phase: "FAULT",
      scheduled_time: "<aws.scheduler.scheduled-time>"
    } | tojson),
    DeadLetterConfig: {
      Arn: $dlq
    },
    RetryPolicy: {
      MaximumRetryAttempts: 0,
      MaximumEventAgeInSeconds: 60
    }
  }' > target-fault.json
```

### Step 2 — Enable Fault-Phase Schedule

```bash
aws scheduler update-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --schedule-expression "rate(1 minute)" \
  --schedule-expression-timezone "UTC" \
  --flexible-time-window '{"Mode":"OFF"}' \
  --state ENABLED \
  --target file://target-fault.json \
  --description "Lab 04 operations event schedule" \
  --region "$AWS_REGION" \
  > evidence/fault-schedule-update.json
```

### Step 3 — Verify Schedule State

```bash
aws scheduler get-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --region "$AWS_REGION" \
  > evidence/schedule-during-fault.json
```

```bash
jq -e '
  .State == "ENABLED"
  and (.Target.Input | fromjson | .event_id) == "SCH-4002"
' evidence/schedule-during-fault.json
```

Expected:

```text
true
```

### Step 4 — Record Fault Time

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > evidence/fault-start.txt
```

### Step 5 — Poll Main SQS Queue

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-main-queue-receive.json
```

### Step 6 — Inspect Main Queue

```bash
jq . evidence/fault-main-queue-receive.json
```

### Step 7 — Verify SCH-4002 Not Observed

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson?
    | select(.event_id == "SCH-4002")
  ]
  | length == 0
' evidence/fault-main-queue-receive.json
```

Expected after IAM propagation:

```text
true
```

### Important Evidence Limitation

A single empty SQS poll does not prove a target invocation failure.

The missing IAM permission and Scheduler diagnostic evidence are required for a reliable investigation.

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

Repeat the receive operation if no diagnostic record appears immediately.

### Step 2 — Inspect Entire DLQ Message

```bash
jq '.Messages[]?' \
  evidence/fault-dlq-receive.json
```

### Step 3 — Inspect Diagnostic Body

```bash
jq '
  .Messages[]?
  | .Body
  | fromjson?
' evidence/fault-dlq-receive.json
```

For Scheduler, the DLQ body may contain invocation information rather than only the original application message.

### Step 4 — Extract Diagnostic Attributes

```bash
jq '
  .Messages[]?
  | {
      error_code:
        .MessageAttributes.ERROR_CODE.StringValue,
      error_message:
        .MessageAttributes.ERROR_MESSAGE.StringValue,
      schedule_arn:
        .MessageAttributes.SCHEDULE_ARN.StringValue,
      target_arn:
        .MessageAttributes.TARGET_ARN.StringValue,
      execution_id:
        .MessageAttributes.EXECUTION_ID.StringValue,
      retry_attempts:
        .MessageAttributes.RETRY_ATTEMPTS.StringValue
    }
' evidence/fault-dlq-receive.json
```

### Step 5 — Inspect Error Code

```bash
jq -r '
  .Messages[]?
  | .MessageAttributes.ERROR_CODE.StringValue
' evidence/fault-dlq-receive.json
```

### Step 6 — Inspect Error Message

```bash
jq -r '
  .Messages[]?
  | .MessageAttributes.ERROR_MESSAGE.StringValue
' evidence/fault-dlq-receive.json
```

### Expected Finding

The failure should indicate that Scheduler could not successfully invoke the SQS target because of missing authorization.

The exact AWS error code and message can vary.

### DLQ Evidence

| Evidence | Purpose |
|---|---|
| ERROR_CODE | Target failure classification |
| ERROR_MESSAGE | Detailed response |
| SCHEDULE_ARN | Identifies the schedule |
| TARGET_ARN | Identifies the invoked target |
| EXECUTION_ID | Correlates execution |
| RETRY_ATTEMPTS | Shows retry handling |

### Important Troubleshooting Note

If the DLQ is empty, investigate whether Scheduler has executed, whether its retry handling has completed, and whether the role can send to the DLQ.

A missing DLQ record does not automatically mean that the target invocation succeeded.

---

## 21. Pause and Investigate the Active Configuration

### Step 1 — Disable Fault-Phase Schedule

```bash
aws scheduler update-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --schedule-expression "rate(1 minute)" \
  --schedule-expression-timezone "UTC" \
  --flexible-time-window '{"Mode":"OFF"}' \
  --state DISABLED \
  --target file://target-fault.json \
  --description "Lab 04 operations event schedule" \
  --region "$AWS_REGION" \
  > evidence/schedule-paused-after-fault.json
```

### Step 2 — Verify Pause

```bash
aws scheduler get-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --query '{State:State,Target:Target.Arn}' \
  --region "$AWS_REGION"
```

Expected:

```text
State = DISABLED
```

### Step 3 — Retrieve IAM Role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME" \
  > evidence/role-during-fault.json
```

### Step 4 — Inspect Trust Policy

```bash
jq '.Role.AssumeRolePolicyDocument' \
  evidence/role-during-fault.json
```

Verify that the principal is:

```text
scheduler.amazonaws.com
```

### Step 5 — Retrieve Permissions

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/execution-permissions-investigation.json
```

### Step 6 — Inspect

```bash
jq '.PolicyDocument.Statement' \
  evidence/execution-permissions-investigation.json
```

### Step 7 — Verify Missing Target Permission

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [
    .PolicyDocument.Statement[]
    | select(
        .Effect == "Allow"
        and .Action == "sqs:SendMessage"
        and .Resource == $queue
      )
  ]
  | length == 0
' evidence/execution-permissions-investigation.json
```

Expected:

```text
true
```

### Step 8 — Retrieve Schedule Configuration

```bash
aws scheduler get-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --region "$AWS_REGION" \
  > evidence/schedule-investigation.json
```

### Step 9 — Inspect

```bash
jq '{
  Name,
  GroupName,
  State,
  ScheduleExpression,
  ScheduleExpressionTimezone,
  Target
}' evidence/schedule-investigation.json
```

The schedule is now deliberately paused.

Use `evidence/schedule-during-fault.json` to confirm it was enabled during the incident.

### Investigation Findings

| Component | Finding |
|---|---|
| Schedule existed | Yes |
| Expression | Valid |
| State during fault | ENABLED |
| Target ARN | Correct |
| Main SQS queue | Exists |
| Role trust | Correct |
| Target SendMessage permission | Missing |
| DLQ SendMessage permission | Present |
| Root cause | Execution-role permission |

---

## 22. CloudWatch Metrics Investigation

EventBridge Scheduler publishes metrics in the `AWS/Scheduler` namespace.

### Relevant Metrics

| Metric | Meaning |
|---|---|
| InvocationAttemptCount | Scheduled invocation attempts |
| TargetErrorCount | Target API errors |
| TargetErrorThrottledCount | Target throttling errors |
| InvocationDroppedCount | Dropped invocations after retry handling |
| InvocationsSentToDeadLetterCount | Successful DLQ deliveries |
| InvocationsFailedToBeSentToDeadLetterCount | Failed DLQ deliveries |

### Step 1 — Set Monitoring Window

```bash
export START_TIME=$(date -u -d '60 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 2 — Discover Scheduler Metrics

```bash
aws cloudwatch list-metrics \
  --namespace AWS/Scheduler \
  --region "$AWS_REGION" \
  > evidence/scheduler-metric-discovery.json
```

### Step 3 — Inspect Metrics and Dimensions

```bash
jq '
  .Metrics[]
  | select(
      .MetricName == "InvocationAttemptCount"
      or .MetricName == "TargetErrorCount"
      or .MetricName == "InvocationsSentToDeadLetterCount"
    )
' evidence/scheduler-metric-discovery.json
```

### Step 4 — Query Invocation Attempts

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Scheduler \
  --metric-name InvocationAttemptCount \
  --dimensions Name=ScheduleGroup,Value="$SCHEDULE_GROUP" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/invocation-attempts.json
```

### Step 5 — Query Target Errors

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Scheduler \
  --metric-name TargetErrorCount \
  --dimensions Name=ScheduleGroup,Value="$SCHEDULE_GROUP" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/target-errors.json
```

### Step 6 — Query DLQ Deliveries

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Scheduler \
  --metric-name InvocationsSentToDeadLetterCount \
  --dimensions Name=ScheduleGroup,Value="$SCHEDULE_GROUP" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/dlq-deliveries.json
```

### Step 7 — Query Failed DLQ Deliveries

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Scheduler \
  --metric-name InvocationsFailedToBeSentToDeadLetterCount \
  --dimensions Name=ScheduleGroup,Value="$SCHEDULE_GROUP" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/dlq-delivery-failures.json
```

### Step 8 — Inspect Results

```bash
jq . evidence/invocation-attempts.json

jq . evidence/target-errors.json

jq . evidence/dlq-deliveries.json

jq . evidence/dlq-delivery-failures.json
```

### Important Monitoring Detail

The `ScheduleGroup` dimension aggregates activity from schedules in the specified group.

Because this lab uses the shared `default` group, other schedules may contribute to these metrics.

The metrics are therefore supporting evidence, while the dedicated DLQ and role configuration provide more specific incident details.

CloudWatch metrics are also best effort and may be delayed.

---

## 23. Root Cause Analysis — Five Whys

### Primary Root Cause

The EventBridge Scheduler execution role lost its permission to call `sqs:SendMessage` on the target queue.

### Five Whys

**Why 1 — Why didn't SCH-4002 reach SQS?**

Scheduler could not successfully invoke the target queue.

**Why 2 — Why did invocation fail?**

The execution role lacked `sqs:SendMessage` permission for the queue.

**Why 3 — Why was the permission missing?**

An IAM policy update removed the main queue Allow statement.

**Why 4 — Why did the schedule remain enabled?**

Schedule state and target authorization are separate configurations.

**Why 5 — How could this be prevented?**

Use reviewed infrastructure as code, test IAM changes, monitor Scheduler target errors, and verify end-to-end delivery after deployments.

### Root Cause Diagram

```text
IAM Execution Role Modified
             |
             v
Target Permission Removed
             |
             v
Scheduler Executes
             |
             v
Execution Role Attempts SendMessage
             |
             X
Authorization Failure
             |
             v
Target Message Not Delivered
             |
             v
Scheduler DLQ Diagnostics
```

### Root Cause Classification

| Category | Finding |
|---|---|
| Primary Service | EventBridge Scheduler |
| Destination | Amazon SQS |
| Failure Type | Target authorization |
| Faulty Resource | Execution role |
| Missing Action | sqs:SendMessage |
| Schedule Expression | Correct |
| Target ARN | Correct |
| DLQ Permission | Preserved |
| Remediation | Restore IAM policy |

---

## 24. Remediation — Restore Execution Permissions

### Step 1 — Restore Healthy Policy

```bash
aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  --policy-document file://scheduler-policy-healthy.json
```

### Step 2 — Retrieve Permissions

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/policy-restored.json
```

### Step 3 — Verify Main Queue Permission

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [
    .PolicyDocument.Statement[]
    | select(
        .Effect == "Allow"
        and .Action == "sqs:SendMessage"
        and .Resource == $queue
      )
  ]
  | length == 1
' evidence/policy-restored.json
```

Expected:

```text
true
```

### Step 4 — Verify DLQ Permission

```bash
jq -e \
  --arg dlq "$DLQ_ARN" '
  [
    .PolicyDocument.Statement[]
    | select(
        .Effect == "Allow"
        and .Action == "sqs:SendMessage"
        and .Resource == $dlq
      )
  ]
  | length == 1
' evidence/policy-restored.json
```

Expected:

```text
true
```

### Remediation Finding

The execution role once again allows Scheduler to send messages to the primary SQS queue while retaining DLQ permissions.

Allow IAM changes to propagate before testing recovery.

---

## 25. Recovery Verification — SCH-4003

### Step 1 — Create Recovery Target

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg dlq "$DLQ_ARN" \
  --arg role "$ROLE_ARN" \
  '{
    Arn: $queue,
    RoleArn: $role,
    Input: ({
      event_id: "SCH-4003",
      task: "OPERATIONS_CHECK",
      phase: "RECOVERY",
      scheduled_time: "<aws.scheduler.scheduled-time>"
    } | tojson),
    DeadLetterConfig: {
      Arn: $dlq
    },
    RetryPolicy: {
      MaximumRetryAttempts: 0,
      MaximumEventAgeInSeconds: 60
    }
  }' > target-recovery.json
```

### Step 2 — Enable Recovery Schedule

```bash
aws scheduler update-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --schedule-expression "rate(1 minute)" \
  --schedule-expression-timezone "UTC" \
  --flexible-time-window '{"Mode":"OFF"}' \
  --state ENABLED \
  --target file://target-recovery.json \
  --description "Lab 04 operations event schedule" \
  --region "$AWS_REGION" \
  > evidence/schedule-recovery-update.json
```

### Step 3 — Verify Configuration

```bash
aws scheduler get-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --region "$AWS_REGION" \
  > evidence/schedule-recovered.json
```

```bash
jq -e '
  .State == "ENABLED"
  and (.Target.Input | fromjson | .event_id) == "SCH-4003"
' evidence/schedule-recovered.json
```

Expected:

```text
true
```

### Step 4 — Receive Recovery Message

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/recovery-receive.json
```

Repeat if necessary until the next scheduled execution occurs.

### Step 5 — Verify SCH-4003

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .event_id == "SCH-4003"
        and .phase == "RECOVERY"
      )
  ]
  | length > 0
' evidence/recovery-receive.json
```

Expected:

```text
true
```

### Step 6 — Delete Verified Recovery Message

```bash
export RECOVERY_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .event_id) == "SCH-4003"
    )
  | .ReceiptHandle
' evidence/recovery-receive.json)

test -n "$RECOVERY_RECEIPT" || {
  echo "Recovery message not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$RECOVERY_RECEIPT" \
  --region "$AWS_REGION"
```

### Step 7 — Disable Schedule After Verification

```bash
aws scheduler update-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --schedule-expression "rate(1 minute)" \
  --schedule-expression-timezone "UTC" \
  --flexible-time-window '{"Mode":"OFF"}' \
  --state DISABLED \
  --target file://target-recovery.json \
  --description "Lab 04 operations event schedule" \
  --region "$AWS_REGION" \
  > evidence/schedule-disabled-final.json
```

### Recovery Comparison

| Check | Baseline | Fault | Recovery |
|---|---|---|---|
| Schedule | ENABLED | ENABLED | ENABLED |
| Target Queue | Correct | Correct | Correct |
| Trust Policy | Correct | Correct | Correct |
| Main Queue Permission | Present | Missing | Restored |
| DLQ Permission | Present | Present | Present |
| Event | SCH-4001 | SCH-4002 | SCH-4003 |
| SQS Delivery | Verified | Not observed | Verified |
| DLQ Evidence | None expected | Failure diagnostics | No new failure expected |
| Root Cause | None | Missing permission | Resolved |

### Recovery Consideration

Restoring permissions does not automatically replay failed invocations already delivered to the DLQ.

Recover those events only when required, using a controlled process that prevents duplicate business actions.

---

## 26. Cloud Security Engineering Considerations

### Least Privilege

Grant Scheduler only the actions necessary to invoke the intended target.

### Execution Role Trust

The role must trust `scheduler.amazonaws.com`.

### Confused-Deputy Protection

Use supported source-account and schedule-group restrictions in production trust policies.

### IAM Policy Review

Review changes to execution-role permissions because removing one statement can disable critical automation.

### Dead-Letter Queues

Use DLQs to preserve diagnostics for failed scheduled invocations.

### Monitoring

Monitor target errors, dropped invocations, and DLQ delivery failures.

### Encryption

If queues use customer-managed KMS keys, configure the required key permissions.

### Event Data Protection

Avoid placing secrets and unnecessary confidential information in schedule input messages.

### Auditability

Review schedule and IAM changes using relevant CloudTrail management events.

### Idempotency

Design downstream processing to handle duplicate or recovered scheduled events.

### Security Principle

**An enabled EventBridge Scheduler schedule can fail because its execution role lacks permission to invoke the target.**

---

## 27. Cost Management and Production Prevention

### Potential AWS Costs

| Resource | Cost Consideration |
|---|---|
| EventBridge Scheduler | Scheduled invocations |
| Primary SQS Queue | API requests |
| Diagnostic DLQ | API requests and message storage |
| CloudWatch | Applicable monitoring usage |
| IAM Role | No separate standard charge |

### Cost Controls

- Use only one recurring schedule.
- Disable the schedule between test phases.
- Avoid unnecessary invocation retries.
- Keep messages small.
- Delete temporary queues and schedules after completion.
- Clean up the execution role.

### Production Prevention

**Infrastructure as Code:** Use Terraform or CloudFormation to manage schedules and IAM policies.

**IAM Validation:** Verify target permissions before deployment.

**Change Management:** Review modifications to Scheduler execution roles.

**Monitoring:** Use CloudWatch alarms for unexpected target failures.

**DLQ Recovery:** Maintain documented procedures for failed schedules.

**End-to-End Testing:** Verify that a scheduled message actually reaches its destination.

### Troubleshooting Decision Tree

```text
Schedule Execution Failure
           |
           v
      GetSchedule
           |
           v
     Check Schedule State
           |
           v
   Check Schedule Expression
           |
           v
      Check Target ARN
           |
           v
     Check Execution Role
           |
           v
       Check Trust Policy
           |
           v
      Check IAM Permissions
           |
       +---+---+
       |       |
     Missing  Present
       |       |
       v       v
 Restore IAM  Inspect DLQ
       |       |
       +---+---+
           |
           v
     Test Scheduled Event
           |
           v
      Verify SQS Receipt
```

---

## 28. Save Environment and Cleanup

### Step 1 — Save Variables

```bash
cat > lab04-resources.env <<EOF
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export ACCOUNT_ID="$ACCOUNT_ID"
export SCHEDULE_NAME="$SCHEDULE_NAME"
export SCHEDULE_GROUP="$SCHEDULE_GROUP"
export SCHEDULE_ARN="$SCHEDULE_ARN"
export QUEUE_NAME="$QUEUE_NAME"
export QUEUE_ARN="$QUEUE_ARN"
export QUEUE_URL="$QUEUE_URL"
export DLQ_NAME="$DLQ_NAME"
export DLQ_ARN="$DLQ_ARN"
export DLQ_URL="$DLQ_URL"
export ROLE_NAME="$ROLE_NAME"
export ROLE_ARN="$ROLE_ARN"
export POLICY_NAME="$POLICY_NAME"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab04-resources.env
```

### Step 2 — Restore Variables Later

```bash
source lab04-resources.env
```

### Step 3 — Verify IAM Role Ownership

```bash
aws iam list-role-tags \
  --role-name "$ROLE_NAME"
```

### Step 4 — Verify Queue Ownership

```bash
aws sqs list-queue-tags \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Step 5 — Verify DLQ Ownership

```bash
aws sqs list-queue-tags \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

Confirm:

```text
Project = EventBridge-Troubleshooting-Lab04
```

### Step 6 — Verify Schedule Is Disabled

```bash
aws scheduler get-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --query '{Name:Name,State:State}' \
  --region "$AWS_REGION"
```

Expected:

```text
State = DISABLED
```

### Step 7 — Preserve DLQ Evidence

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

Before deleting the DLQ, determine whether any failed business events require recovery.

### Step 8 — Delete Schedule

```bash
aws scheduler delete-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --region "$AWS_REGION"
```

### Step 9 — Delete Inline IAM Policy

```bash
aws iam delete-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$POLICY_NAME"
```

### Step 10 — Delete Execution Role

```bash
aws iam delete-role \
  --role-name "$ROLE_NAME"
```

### Step 11 — Delete Main Queue

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Step 12 — Delete Diagnostic DLQ

```bash
aws sqs delete-queue \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

### Step 13 — Verify Cleanup

```bash
aws scheduler get-schedule \
  --name "$SCHEDULE_NAME" \
  --group-name "$SCHEDULE_GROUP" \
  --region "$AWS_REGION"
```

```bash
aws iam get-role \
  --role-name "$ROLE_NAME"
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

Expected: resource-not-found responses once deletion completes.

### Cleanup Summary

| Resource | Expected Final State |
|---|---|
| Scheduler Schedule | Deleted |
| Default Schedule Group | Preserved |
| Execution Role | Deleted |
| IAM Inline Policy | Deleted |
| Target SQS Queue | Deleted |
| Diagnostic DLQ | Deleted |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-EB-004 |
| AWS Service | EventBridge Scheduler |
| Target Service | Amazon SQS |
| Region | us-east-1 |
| Schedule | eb-lab04-operations-schedule |
| Schedule Expression | rate(1 minute) |
| Execution Role | eb-lab04-scheduler-execution-role |
| Target Queue | eb-lab04-operations-queue |
| Diagnostic DLQ | eb-lab04-scheduler-dlq |
| Baseline Event | SCH-4001 |
| Fault Event | SCH-4002 |
| Recovery Event | SCH-4003 |
| Fault | Missing sqs:SendMessage permission |
| Root Cause | Incorrect IAM execution-role policy |
| Remediation | Restore least-privilege permission |
| Verification | Successful SQS receipt |
| Incident Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured WSL2 and AWS CLI |
| SQS Setup | Created target queue |
| DLQ Setup | Created diagnostic queue |
| IAM Setup | Created execution role |
| Permissions | Granted target and DLQ access |
| Schedule Setup | Created recurring schedule |
| Baseline | Delivered SCH-4001 |
| Pause | Disabled schedule |
| Fault Injection | Removed target permission |
| Fault Phase | Enabled SCH-4002 schedule |
| Detection | Target message not received |
| Investigation | Inspected IAM and DLQ |
| Monitoring | Checked Scheduler metrics |
| Root Cause | Missing sqs:SendMessage |
| Remediation | Restored IAM permission |
| Recovery | Delivered SCH-4003 |
| Cleanup | Removed temporary resources |

This timeline represents the simulated troubleshooting procedure, not measured timestamps.

### Interview Questions and Answers

**Q1. What is EventBridge Scheduler?**

A managed AWS service that runs scheduled tasks.

**Q2. What is the difference between EventBridge Scheduler and EventBridge rules?**

Scheduler is primarily for time-based execution. EventBridge event-pattern rules route events according to matching conditions.

**Q3. What schedule expressions are supported?**

Rate, cron, and one-time at expressions.

**Q4. What does flexible time window OFF mean?**

Scheduler does not use a configurable flexible delivery window, although it still operates with minute-level scheduling precision.

**Q5. What service principal does Scheduler use?**

`scheduler.amazonaws.com`.

**Q6. What is the execution role?**

The IAM role Scheduler assumes to invoke a target.

**Q7. What permission does Scheduler require for an SQS target?**

`sqs:SendMessage`.

**Q8. Why can an enabled schedule fail?**

Its execution role may lack target permissions, or another target or configuration problem may exist.

**Q9. What is the purpose of a Scheduler DLQ?**

It retains diagnostic information for failed invocations.

**Q10. Which permission allows Scheduler to write to its DLQ?**

`sqs:SendMessage` on the configured DLQ.

**Q11. What is TargetErrorCount?**

A CloudWatch metric tracking target API errors.

**Q12. What is InvocationAttemptCount?**

A metric reporting Scheduler invocation attempts.

**Q13. What is InvocationsSentToDeadLetterCount?**

A metric tracking successful delivery of failed-invocation information to Scheduler DLQs.

**Q14. Why might the DLQ remain empty despite target failures?**

The DLQ might be misconfigured, the execution role might lack DLQ permissions, or failure processing might not yet be complete.

**Q15. How can a wrong time zone affect a schedule?**

It may cause execution at an unexpected local time.

**Q16. Why is IAM trust different from IAM permissions?**

Trust determines who can assume a role. Permissions determine the actions that role can perform.

**Q17. Why should update-schedule commands preserve existing configuration?**

Omitted optional settings can reset to defaults during updates.

**Q18. Does restoring permissions automatically replay DLQ messages?**

No.

**Q19. How can you prevent scheduled task failures?**

Use infrastructure as code, permission validation, monitoring, DLQs, and end-to-end tests.

**Q20. How would you explain this lab in an interview?**

I created an Amazon EventBridge Scheduler schedule that sent operational events to an SQS queue every minute.

I configured a dedicated IAM execution role and diagnostic DLQ.

After confirming successful delivery, I deliberately removed the role's sqs:SendMessage permission for the target queue while preserving its DLQ permission.

The schedule remained enabled, but target invocation failed.

I investigated the Scheduler configuration, execution-role trust and permissions, CloudWatch metrics, and DLQ diagnostics.

I identified the missing IAM permission as the root cause, restored it, and verified successful delivery of a new scheduled event.

This demonstrated Scheduler troubleshooting, IAM authorization analysis, DLQ investigation, incident response, and recovery verification.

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
│   ├── README.md
│   ├── .gitignore
│   ├── scheduler-trust-policy.json
│   ├── scheduler-policy-healthy.json
│   ├── scheduler-policy-faulty.json
│   ├── target-baseline.json
│   ├── target-fault.json
│   ├── target-recovery.json
│   ├── lab04-resources.env
│   │
│   └── evidence/
│       ├── queue-created.json
│       ├── queue-baseline.json
│       ├── dlq-created.json
│       ├── dlq-baseline.json
│       ├── role-created.json
│       ├── role-baseline.json
│       ├── role-policy-baseline.json
│       ├── schedule-created.json
│       ├── schedule-baseline.json
│       ├── baseline-receive.json
│       ├── schedule-paused-before-fault.json
│       ├── policy-before-fault.json
│       ├── policy-after-fault.json
│       ├── fault-schedule-update.json
│       ├── schedule-during-fault.json
│       ├── fault-start.txt
│       ├── fault-main-queue-receive.json
│       ├── fault-dlq-receive.json
│       ├── schedule-paused-after-fault.json
│       ├── role-during-fault.json
│       ├── execution-permissions-investigation.json
│       ├── schedule-investigation.json
│       ├── scheduler-metric-discovery.json
│       ├── invocation-attempts.json
│       ├── target-errors.json
│       ├── dlq-deliveries.json
│       ├── dlq-delivery-failures.json
│       ├── policy-restored.json
│       ├── schedule-recovery-update.json
│       ├── schedule-recovered.json
│       ├── recovery-receive.json
│       ├── schedule-disabled-final.json
│       └── dlq-final-receive.json
│
├── 05-eventbridge-to-lambda-permission-error/
├── 06-eventbridge-to-sqs-failure/
├── 07-dead-letter-queue-configuration/
├── 08-event-archive-and-replay-troubleshooting/
├── 09-eventbridge-cross-account-event-failure/
└── 10-eventbridge-pipes-processing-failure/
```

### Recommended Public GitHub Structure

```text
04-eventbridge-schedule-failure/
├── README.md
├── .gitignore
└── scheduler-trust-policy.json
```

Generated IAM policies, environment variables, target configuration files containing account-specific ARNs, and private AWS evidence are excluded from Git by default.

The README contains the commands needed to recreate them.

### Recommended `.gitignore`

```gitignore
# Private AWS evidence
evidence/

# Generated IAM policies
scheduler-policy-healthy.json
scheduler-policy-faulty.json

# Generated target configurations
target-baseline.json
target-fault.json
target-recovery.json

# Local environment
lab04-resources.env
.env
.env.*

# Logs and credentials
*.log
*.pem
*.key
```

### Skills Demonstrated

- Amazon EventBridge Scheduler.
- Recurring schedules.
- Rate expressions.
- Schedule states.
- Scheduler execution roles.
- IAM trust policies.
- IAM inline policies.
- `scheduler.amazonaws.com`.
- `sts:AssumeRole`.
- `sqs:SendMessage`.
- Amazon SQS targets.
- Scheduler dead-letter queues.
- Retry policies.
- CloudWatch Scheduler metrics.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq JSON processing.
- Controlled fault injection.
- IAM authorization troubleshooting.
- Root cause analysis.
- Production incident remediation.
- Cloud Security Engineering.
- AWS resource cleanup.

### Lessons Learned

This lab demonstrates that an enabled EventBridge Scheduler schedule does not guarantee successful target execution.

We created a recurring schedule, an SQS target, a diagnostic DLQ, and a dedicated IAM execution role.

We established a healthy baseline by receiving SCH-4001 from the target queue.

Next, we removed the execution role's SendMessage permission for the main SQS queue while keeping DLQ permission intact.

The schedule remained enabled, but scheduled events could no longer reach the target.

We investigated the execution role, IAM permissions, target configuration, CloudWatch metrics, and DLQ records.

The root cause was the missing target permission.

We restored the correct IAM policy and verified delivery of SCH-4003.

Finally, we disabled and deleted the schedule and cleaned up the temporary queues and execution role.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-EB-004 |
| Scenario | EventBridge Schedule Failure |
| Schedule | eb-lab04-operations-schedule |
| Schedule Expression | rate(1 minute) |
| Target Queue | eb-lab04-operations-queue |
| Diagnostic DLQ | eb-lab04-scheduler-dlq |
| Execution Role | eb-lab04-scheduler-execution-role |
| Baseline Event | SCH-4001 |
| Baseline Delivery | Successful |
| Fault Injection | Remove target IAM permission |
| Fault Event | SCH-4002 |
| Fault Observation | Target message not received |
| Root Cause | Missing sqs:SendMessage |
| Remediation | Restore IAM permission |
| Recovery Event | SCH-4003 |
| Recovery Delivery | Verified |
| CloudWatch | Investigated |
| DLQ | Inspected |
| Security Review | Covered |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon EventBridge Scheduler is commonly used to automate recurring cloud operations.

A schedule can exist, remain enabled, and use a valid expression while failing to invoke its target because of missing IAM permissions.

Cloud Engineers and Cloud Security Engineers must verify schedule configuration, execution-role trust, target permissions, CloudWatch metrics, and DLQ diagnostics independently.

This lab demonstrates how to reproduce a Scheduler authorization failure, investigate its root cause, restore least-privilege permissions, and verify successful delivery.

**Key Takeaway:** A schedule being ENABLED does not mean its target invocation succeeded. Always verify execution-role permissions and actual target delivery.

---

## Official AWS Documentation

- [Amazon EventBridge Scheduler User Guide](https://docs.aws.amazon.com/scheduler/latest/UserGuide/what-is-scheduler.html)
- [Getting Started with EventBridge Scheduler](https://docs.aws.amazon.com/scheduler/latest/UserGuide/getting-started.html)
- [Managing Schedules](https://docs.aws.amazon.com/scheduler/latest/UserGuide/managing-schedule.html)
- [Changing Schedule State](https://docs.aws.amazon.com/scheduler/latest/UserGuide/managing-schedule-state.html)
- [Scheduler Execution Roles](https://docs.aws.amazon.com/scheduler/latest/UserGuide/setting-up.html)
- [Scheduler Dead-Letter Queues](https://docs.aws.amazon.com/scheduler/latest/UserGuide/configuring-schedule-dlq.html)
- [Monitoring Scheduler with CloudWatch](https://docs.aws.amazon.com/scheduler/latest/UserGuide/monitoring-cloudwatch.html)
- [Troubleshooting EventBridge Scheduler](https://docs.aws.amazon.com/scheduler/latest/UserGuide/troubleshooting.html)
- [AWS CLI — CreateSchedule](https://docs.aws.amazon.com/cli/latest/reference/scheduler/create-schedule.html)
- [AWS CLI — UpdateSchedule](https://docs.aws.amazon.com/cli/latest/reference/scheduler/update-schedule.html)
- [AWS CLI — GetSchedule](https://docs.aws.amazon.com/cli/latest/reference/scheduler/get-schedule.html)
- [AWS CLI — DeleteSchedule](https://docs.aws.amazon.com/cli/latest/reference/scheduler/delete-schedule.html)
- [Amazon EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)