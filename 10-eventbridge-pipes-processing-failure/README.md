
# Lab 10 — Amazon EventBridge Pipes Processing Failure

## 01. Incident Overview

| Field | Details |
|---|---|
| Incident ID | EB-PIPES-010 |
| AWS Service | Amazon EventBridge Pipes |
| Severity | SEV-2 (Simulated) |
| Category | Event Processing / IAM / Serverless |
| Environment | AWS us-east-1 |
| Source | Amazon SQS |
| Target | AWS Lambda |
| Root Cause | Missing Lambda invocation permission |
| Investigation Tools | AWS CLI, CloudWatch, IAM, SQS |
| Operating System | WSL2 Ubuntu |
| Status | Reproducible Training Scenario |

### Incident Summary

A production application uses Amazon EventBridge Pipes to process messages arriving in an Amazon SQS queue.

Under normal conditions, EventBridge Pipes retrieves messages from the queue and forwards them to an AWS Lambda function.

After an incorrect IAM policy deployment, the pipe can no longer invoke its Lambda target.

Messages remain unprocessed, retry attempts increase, and application processing is interrupted.

The Cloud Engineering team must investigate the failure, identify the root cause, restore processing, and verify successful recovery.

---

## 02. Learning Objectives

After completing this lab, you will understand how to:

1. Create an EventBridge Pipe using AWS CLI.
2. Connect Amazon SQS with AWS Lambda.
3. Configure least-privilege IAM execution roles.
4. Establish a healthy event-processing baseline.
5. Inject an IAM permission failure.
6. Diagnose target invocation failures.
7. Investigate pipe states and execution logs.
8. Analyze SQS message-processing behavior.
9. Remediate an incorrect IAM policy.
10. Verify successful event processing.
11. Implement monitoring and operational safeguards.
12. Clean up all AWS resources.

---

## 03. Production Architecture

### Healthy Architecture

```mermaid
flowchart TD
    A[Application Producer] --> B[Amazon SQS Queue]
    B --> C[EventBridge Pipe]
    D[IAM Execution Role] --> C
    C --> E[AWS Lambda]
    E --> F[CloudWatch Logs]
    C --> G[Pipe Execution Logs]
    B --> H[SQS Dead-Letter Queue]
```

### Healthy Processing Flow

1. Application publishes a message.
2. Amazon SQS stores the message.
3. EventBridge Pipes polls the queue.
4. EventBridge assumes its execution role.
5. EventBridge invokes the Lambda target.
6. Lambda processes the message.
7. Lambda writes execution logs.
8. EventBridge removes successfully processed messages from SQS.

### Broken Architecture

```mermaid
flowchart TD
    A[Application Producer] --> B[Amazon SQS]
    B --> C[EventBridge Pipe]
    D[IAM Execution Role] --> C
    C --> E{Lambda Invoke Permission?}
    E -->|Denied| F[Target Invocation Failure]
    F --> G[Processing Retries]
    G --> H[Message Remains Unprocessed]
    H --> I[Possible SQS DLQ]
    F --> J[CloudWatch Error Logs]
```

**Important:** A running pipe does not necessarily mean that messages are processing successfully.

---

## 04. Expected Symptoms

During this incident, engineers may observe:

- Lambda target invocations failing.
- EventBridge Pipes execution failures.
- AccessDenied errors in execution logs.
- SQS messages remaining unprocessed.
- Increasing message age.
- Repeated processing attempts.
- Messages eventually reaching an SQS DLQ.
- Missing application-processing logs.
- Possible pipe state changes if source polling fails.

A permission failure involving the target does not always stop the pipe itself.

---

## 05. Troubleshooting Workflow

```text
Incident Detected
       |
       v
Check Pipe State
       |
       v
Verify Source Queue
       |
       v
Inspect Pipe Configuration
       |
       v
Review Execution Logs
       |
       v
Inspect IAM Execution Role
       |
       v
Identify Missing Permission
       |
       v
Restore IAM Policy
       |
       v
Verify Lambda Processing
       |
       v
Check Queue Backlog
       |
       v
Document Root Cause
```

---

## 06. Prerequisites

Required tools:

- WSL2 Ubuntu
- AWS CLI v2
- Bash
- Python 3
- zip
- jq
- AWS account with sufficient permissions

Check your environment:

```bash
aws --version
python3 --version
jq --version
zip -v
```

Confirm authentication:

```bash
aws sts get-caller-identity
```

The operator must have permission to manage SQS, Lambda, EventBridge Pipes, IAM roles and policies, and CloudWatch Logs.

The operator must also have `iam:PassRole` for the roles used by Lambda and EventBridge Pipes.

### Safety

Run this lab in a sandbox AWS account.

Do not modify production IAM roles, queues, or Lambda functions.

This lab intentionally creates an authorization failure.

AWS resources can generate charges. Review the resources created and complete cleanup after the exercise.

---

## 07. Repository Structure

```text
10-eventbridge-pipes-processing-failure/
│
├── README.md
│
├── lambda/
│   └── handler.py
│
├── policies/
│   ├── lambda-trust.json
│   ├── pipes-trust.json
│   ├── pipes-policy.json
│   └── pipes-broken-policy.json
│
├── evidence/
│   ├── baseline/
│   ├── incident/
│   └── recovery/
│
└── artifacts/
    └── lambda.zip
```

The evidence and artifacts folders contain files produced during the hands-on exercise.

Do not commit sensitive log payloads, credentials, or private production information.

---

## 08. AWS Environment Configuration

Set your AWS Region:

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""
```

Get your AWS account ID:

```bash
export ACCOUNT_ID=$(
  aws sts get-caller-identity \
    --query Account \
    --output text
)
```

Set resource names:

```bash
export LAB_PREFIX="eb-pipes-lab10"

export QUEUE_NAME="${LAB_PREFIX}-source"
export DLQ_NAME="${LAB_PREFIX}-dlq"

export FUNCTION_NAME="${LAB_PREFIX}-processor"

export PIPE_NAME="${LAB_PREFIX}-pipe"

export LAMBDA_ROLE_NAME="${LAB_PREFIX}-lambda-role"
export PIPE_ROLE_NAME="${LAB_PREFIX}-execution-role"

export POLICY_NAME="${LAB_PREFIX}-permissions"

export PIPE_LOG_GROUP="/aws/events/${PIPE_NAME}"
```

Create the working directory:

```bash
mkdir -p 10-eventbridge-pipes-processing-failure

cd 10-eventbridge-pipes-processing-failure

mkdir -p lambda policies artifacts

mkdir -p evidence/{baseline,incident,recovery}
```

Confirm the configuration:

```bash
echo "$AWS_REGION"
echo "$ACCOUNT_ID"
echo "$PIPE_NAME"
```

---

## 09. Create the Amazon SQS Dead-Letter Queue

Create a DLQ:

```bash
aws sqs create-queue \
  --queue-name "$DLQ_NAME"
```

Retrieve its URL:

```bash
export DLQ_URL=$(
  aws sqs get-queue-url \
    --queue-name "$DLQ_NAME" \
    --query QueueUrl \
    --output text
)
```

Retrieve its ARN:

```bash
export DLQ_ARN=$(
  aws sqs get-queue-attributes \
    --queue-url "$DLQ_URL" \
    --attribute-names QueueArn \
    --query 'Attributes.QueueArn' \
    --output text
)
```

Verify:

```bash
echo "$DLQ_URL"
echo "$DLQ_ARN"
```

The DLQ stores messages that repeatedly fail processing.

---

## 10. Create the Source Queue

Create the source queue:

```bash
aws sqs create-queue \
  --queue-name "$QUEUE_NAME" \
  --attributes VisibilityTimeout=120
```

Retrieve the queue URL:

```bash
export QUEUE_URL=$(
  aws sqs get-queue-url \
    --queue-name "$QUEUE_NAME" \
    --query QueueUrl \
    --output text
)
```

Retrieve its ARN:

```bash
export QUEUE_ARN=$(
  aws sqs get-queue-attributes \
    --queue-url "$QUEUE_URL" \
    --attribute-names QueueArn \
    --query 'Attributes.QueueArn' \
    --output text
)
```

Configure the redrive policy:

```bash
jq -n \
  --arg arn "$DLQ_ARN" \
  '{
    RedrivePolicy: (
      {
        deadLetterTargetArn: $arn,
        maxReceiveCount: 5
      } | tojson
    )
  }' > artifacts/queue-attributes.json
```

Apply the configuration:

```bash
aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://artifacts/queue-attributes.json
```

Verify:

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names All \
  --query 'Attributes'
```

### Important Concepts

**Visibility Timeout**

The period during which an SQS message becomes temporarily invisible after being received.

**maxReceiveCount**

The number of receives permitted before SQS moves a repeatedly failing message to its configured DLQ.

**Dead-Letter Queue**

A separate queue used to retain messages that cannot be processed successfully.

---

## 11. Create the Lambda Execution Role

Create the Lambda trust policy:

```bash
cat > policies/lambda-trust.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF
```

Create the IAM role:

```bash
aws iam create-role \
  --role-name "$LAMBDA_ROLE_NAME" \
  --assume-role-policy-document \
    file://policies/lambda-trust.json
```

Attach the AWS-managed basic logging policy:

```bash
aws iam attach-role-policy \
  --role-name "$LAMBDA_ROLE_NAME" \
  --policy-arn \
    arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
```

Export its ARN:

```bash
export LAMBDA_ROLE_ARN="arn:aws:iam::$ACCOUNT_ID:role/$LAMBDA_ROLE_NAME"
```

---

## 12. Create the Lambda Function

Create the function source code:

```bash
cat > lambda/handler.py <<'EOF'
import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def lambda_handler(event, context):

    records = event if isinstance(event, list) else [event]

    processed = []

    for record in records:

        body = record.get("body", "")

        try:
            message = json.loads(body)
        except (json.JSONDecodeError, TypeError):
            message = {"raw_body": body}

        logger.info(
            "PROCESSED_MESSAGE %s",
            json.dumps(message)
        )

        processed.append(message)

    return {
        "statusCode": 200,
        "processedCount": len(processed)
    }
EOF
```

Package the Lambda code:

```bash
cd lambda

zip ../artifacts/lambda.zip handler.py

cd ..
```

Give IAM a short opportunity to propagate its new role.

Create the function:

```bash
aws lambda create-function \
  --function-name "$FUNCTION_NAME" \
  --runtime python3.12 \
  --handler handler.lambda_handler \
  --role "$LAMBDA_ROLE_ARN" \
  --zip-file fileb://artifacts/lambda.zip \
  --timeout 10 \
  --memory-size 128
```

Wait for the function to become active:

```bash
aws lambda wait function-active \
  --function-name "$FUNCTION_NAME"
```

Export its ARN:

```bash
export FUNCTION_ARN=$(
  aws lambda get-function \
    --function-name "$FUNCTION_NAME" \
    --query Configuration.FunctionArn \
    --output text
)
```

Verify:

```bash
aws lambda get-function \
  --function-name "$FUNCTION_NAME" \
  --query 'Configuration.[FunctionName,State,Runtime]'
```

Expected function state:

```text
Active
```

---

## 13. Create the EventBridge Pipes Execution Role

EventBridge Pipes needs an IAM execution role to access its source and invoke its target.

Create the trust policy:

```bash
cat > policies/pipes-trust.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "pipes.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF
```

Create the role:

```bash
aws iam create-role \
  --role-name "$PIPE_ROLE_NAME" \
  --assume-role-policy-document \
    file://policies/pipes-trust.json
```

Export its ARN:

```bash
export PIPE_ROLE_ARN="arn:aws:iam::$ACCOUNT_ID:role/$PIPE_ROLE_NAME"
```

### Required Permissions

For this architecture, the execution role must allow:

| Permission | Purpose |
|---|---|
| sqs:ReceiveMessage | Retrieve source messages |
| sqs:DeleteMessage | Remove successfully processed messages |
| sqs:GetQueueAttributes | Inspect queue attributes |
| lambda:InvokeFunction | Invoke the target |
| logs:CreateLogStream | Create execution log streams |
| logs:PutLogEvents | Publish execution logs |

---

## 14. Configure the Healthy IAM Policy

Generate the execution role policy:

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg function "$FUNCTION_ARN" \
  --arg loggroup "$PIPE_LOG_GROUP" \
  --arg region "$AWS_REGION" \
  --arg account "$ACCOUNT_ID" \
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
        Resource: $queue
      },
      {
        Sid: "InvokeLambdaTarget",
        Effect: "Allow",
        Action: "lambda:InvokeFunction",
        Resource: $function
      },
      {
        Sid: "WritePipeLogs",
        Effect: "Allow",
        Action: [
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ],
        Resource: (
          "arn:aws:logs:" +
          $region + ":" + $account +
          ":log-group:" + $loggroup + ":*"
        )
      }
    ]
  }' > policies/pipes-policy.json
```

Attach the policy:

```bash
aws iam put-role-policy \
  --role-name "$PIPE_ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  --policy-document file://policies/pipes-policy.json
```

Verify:

```bash
aws iam get-role-policy \
  --role-name "$PIPE_ROLE_NAME" \
  --policy-name "$POLICY_NAME"
```

The policy grants narrowly scoped permissions to the source queue, Lambda target, and log group.

---

## 15. Create the EventBridge Pipes Log Group

Create a CloudWatch log group:

```bash
aws logs create-log-group \
  --log-group-name "$PIPE_LOG_GROUP"
```

Set log retention:

```bash
aws logs put-retention-policy \
  --log-group-name "$PIPE_LOG_GROUP" \
  --retention-in-days 7
```

Export the ARN:

```bash
export PIPE_LOG_ARN="arn:aws:logs:$AWS_REGION:$ACCOUNT_ID:log-group:$PIPE_LOG_GROUP"
```

Create the logging configuration:

```bash
jq -n \
  --arg arn "$PIPE_LOG_ARN" \
  '{
    Level: "TRACE",
    IncludeExecutionData: [],
    CloudwatchLogsLogDestination: {
      LogGroupArn: $arn
    }
  }' > artifacts/pipe-logging.json
```

TRACE logging provides detailed diagnostic records.

Execution payload logging is intentionally disabled because payloads may contain sensitive application data.

---

## 16. Create the EventBridge Pipe

Create the pipe:

```bash
aws pipes create-pipe \
  --name "$PIPE_NAME" \
  --desired-state RUNNING \
  --role-arn "$PIPE_ROLE_ARN" \
  --source "$QUEUE_ARN" \
  --target "$FUNCTION_ARN" \
  --source-parameters \
    '{"SqsQueueParameters":{"BatchSize":1}}' \
  --log-configuration file://artifacts/pipe-logging.json
```

We use a batch size of one to simplify incident analysis.

Check the pipe:

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --query \
    '{Name:Name,State:CurrentState,Reason:StateReason}'
```

EventBridge may initially show `CREATING`.

Check again after provisioning finishes.

Expected healthy state:

```text
RUNNING
```

### Production Consideration

For production environments, batch sizes should be chosen based on throughput, processing cost, latency, and the target's ability to handle batches.

---

## 17. Verify the Healthy Baseline

Publish a test message:

```bash
aws sqs send-message \
  --queue-url "$QUEUE_URL" \
  --message-body \
    '{"orderId":"ORDER-1001","status":"created"}'
```

Check Lambda logs:

```bash
aws logs tail \
  "/aws/lambda/$FUNCTION_NAME" \
  --since 10m
```

Expected application log:

```text
PROCESSED_MESSAGE {"orderId": "ORDER-1001", "status": "created"}
```

Inspect the source queue:

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names \
    ApproximateNumberOfMessages \
    ApproximateNumberOfMessagesNotVisible
```

After successful processing, both approximate counts should eventually return to zero.

### Save Baseline Evidence

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  > evidence/baseline/pipe.json
```

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names All \
  > evidence/baseline/sqs.json
```

```bash
aws iam get-role-policy \
  --role-name "$PIPE_ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/baseline/iam-policy.json
```

```bash
aws logs tail \
  "/aws/lambda/$FUNCTION_NAME" \
  --since 10m \
  > evidence/baseline/lambda-logs.txt
```

The baseline establishes that the architecture works before fault injection.

---

## 18. Fault Injection — Remove Lambda Invocation Permission

### Incident Scenario

A new IAM configuration is deployed.

The updated policy accidentally removes permission to invoke the Lambda target.

The EventBridge Pipe can still access its source queue, but cannot complete target invocation.

### Create the Broken Policy

```bash
jq '
  .Statement |= map(
    select(.Sid != "InvokeLambdaTarget")
  )
' policies/pipes-policy.json \
  > policies/pipes-broken-policy.json
```

Inspect the broken policy:

```bash
cat policies/pipes-broken-policy.json | jq .
```

Verify that `lambda:InvokeFunction` is absent.

### Apply the Broken Policy

```bash
aws iam put-role-policy \
  --role-name "$PIPE_ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  --policy-document \
    file://policies/pipes-broken-policy.json
```

Verify the change:

```bash
aws iam get-role-policy \
  --role-name "$PIPE_ROLE_NAME" \
  --policy-name "$POLICY_NAME"
```

### Generate a Failed Transaction

After the policy change has propagated, publish a message:

```bash
aws sqs send-message \
  --queue-url "$QUEUE_URL" \
  --message-body \
    '{"orderId":"ORDER-2001","status":"payment_pending"}'
```

The pipe should now experience a target invocation authorization failure.

**Important:** IAM changes are eventually consistent. If the first message is processed successfully using previously cached permissions, repeat the test after propagation.

Do not continuously publish messages.

---

## 19. Confirm the Production Incident

Start with the pipe state:

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --query \
    '{Name:Name,State:CurrentState,Reason:StateReason}'
```

A target invocation error may occur even if the pipe remains `RUNNING`.

Next, inspect SQS:

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names \
    ApproximateNumberOfMessages \
    ApproximateNumberOfMessagesNotVisible
```

Interpret the results:

| Observation | Possible Explanation |
|---|---|
| Visible messages increasing | Processing is delayed or failing |
| Not-visible messages increasing | Messages are currently being processed or retried |
| Messages disappearing | Processing succeeded or messages reached the DLQ |
| Lambda invocation absent | Target permission or target configuration issue |

SQS approximate counters are not exact real-time measurements.

### Capture Incident Evidence

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  > evidence/incident/pipe.json
```

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names All \
  > evidence/incident/sqs.json
```

---

## 20. Investigate CloudWatch Execution Logs

Read EventBridge Pipes logs:

```bash
aws logs tail "$PIPE_LOG_GROUP" \
  --since 15m
```

Search for failures:

```bash
aws logs filter-log-events \
  --log-group-name "$PIPE_LOG_GROUP" \
  --filter-pattern '"ERROR"' \
  --query 'events[*].[timestamp,message]' \
  --output text
```

Search for denied operations:

```bash
aws logs filter-log-events \
  --log-group-name "$PIPE_LOG_GROUP" \
  --filter-pattern '"AccessDenied"' \
  --query 'events[*].[timestamp,message]' \
  --output text
```

Look for errors involving:

```text
AccessDeniedException
lambda:InvokeFunction
TARGET_INVOCATION_FAILED
TARGET_STAGE_FAILED
```

The actual message and event type can vary.

### Investigation Questions

- Was the pipe able to read SQS?
- Did it reach the Lambda invocation stage?
- Was the invocation rejected?
- Did the Lambda function execute?
- Did any messages reach the DLQ?

### Save Logs

```bash
aws logs tail "$PIPE_LOG_GROUP" \
  --since 30m \
  > evidence/incident/pipe-logs.txt
```

---

## 21. Investigate IAM Execution Role

First, identify the role used by the pipe:

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --query RoleArn \
  --output text
```

Inspect its policy:

```bash
aws iam get-role-policy \
  --role-name "$PIPE_ROLE_NAME" \
  --policy-name "$POLICY_NAME"
```

The broken policy no longer contains:

```json
{
  "Sid": "InvokeLambdaTarget",
  "Effect": "Allow",
  "Action": "lambda:InvokeFunction",
  "Resource": "LAMBDA_FUNCTION_ARN"
}
```

The example above uses a placeholder ARN for explanation.

### Validate Using IAM Policy Simulator

```bash
aws iam simulate-principal-policy \
  --policy-source-arn "$PIPE_ROLE_ARN" \
  --action-names lambda:InvokeFunction \
  --resource-arns "$FUNCTION_ARN" \
  --query \
    'EvaluationResults[*].[EvalActionName,EvalDecision]' \
  --output table
```

Expected simulated decision:

```text
implicitDeny
```

The simulator is useful for investigating identity-based permissions.

However, simulation does not replace an actual invocation test. Other authorization controls, such as SCPs and resource policies, can affect real requests.

### Save IAM Evidence

```bash
aws iam get-role-policy \
  --role-name "$PIPE_ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  > evidence/incident/iam-policy.json
```

---

## 22. Determine the Root Cause

### Root Cause

The EventBridge Pipes execution role lost the `lambda:InvokeFunction` permission.

As a result, EventBridge Pipes could retrieve messages from its source but could not invoke the Lambda target.

### Five Whys Analysis

**Why 1: Why did messages fail processing?**

Because the EventBridge Pipe could not invoke its Lambda target.

**Why 2: Why was Lambda invocation unsuccessful?**

Because the invocation request was denied.

**Why 3: Why was the request denied?**

Because the execution role did not allow `lambda:InvokeFunction`.

**Why 4: Why was the permission missing?**

Because an IAM policy update removed the required statement.

**Why 5: Why was the change not caught earlier?**

Because the simulated environment lacked a policy regression test and post-deployment end-to-end validation.

### Root Cause Classification

```text
Primary Cause:
IAM Configuration Error

Failure Domain:
Target Invocation

Affected Service:
EventBridge Pipes

Affected Integration:
SQS → Lambda

Remediation:
Restore Lambda Invoke Permission
```

---

## 23. Remediation — Restore the IAM Permission

Restore the original healthy policy:

```bash
aws iam put-role-policy \
  --role-name "$PIPE_ROLE_NAME" \
  --policy-name "$POLICY_NAME" \
  --policy-document \
    file://policies/pipes-policy.json
```

Verify the role:

```bash
aws iam get-role-policy \
  --role-name "$PIPE_ROLE_NAME" \
  --policy-name "$POLICY_NAME"
```

Confirm that the following permission exists:

```json
{
  "Sid": "InvokeLambdaTarget",
  "Effect": "Allow",
  "Action": "lambda:InvokeFunction",
  "Resource": "LAMBDA_FUNCTION_ARN"
}
```

Again, the resource value shown above is illustrative. The generated policy contains the actual Lambda ARN.

### Reevaluate the IAM Permission

```bash
aws iam simulate-principal-policy \
  --policy-source-arn "$PIPE_ROLE_ARN" \
  --action-names lambda:InvokeFunction \
  --resource-arns "$FUNCTION_ARN" \
  --query \
    'EvaluationResults[*].[EvalActionName,EvalDecision]' \
  --output table
```

Expected:

```text
allowed
```

Allow IAM changes to propagate before performing the final verification.

### Pipe Recovery

If the pipe remains `RUNNING`, the corrected permission should allow subsequent processing attempts.

Do not restart the pipe unnecessarily.

If the pipe has stopped and its failure condition has been resolved, inspect `StateReason`, then start it:

```bash
aws pipes start-pipe \
  --name "$PIPE_NAME"
```

Use the start command only when the pipe is actually stopped.

---

## 24. Verify Successful Recovery

Send a new test message:

```bash
aws sqs send-message \
  --queue-url "$QUEUE_URL" \
  --message-body \
    '{"orderId":"ORDER-3001","status":"recovered"}'
```

Inspect Lambda logs:

```bash
aws logs tail \
  "/aws/lambda/$FUNCTION_NAME" \
  --since 10m
```

Expected application log:

```text
PROCESSED_MESSAGE {"orderId": "ORDER-3001", "status": "recovered"}
```

Check the pipe:

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --query \
    '{Name:Name,State:CurrentState,Reason:StateReason}'
```

Expected state:

```text
RUNNING
```

Inspect source queue backlog:

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names \
    ApproximateNumberOfMessages \
    ApproximateNumberOfMessagesNotVisible
```

Inspect DLQ counts:

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names ApproximateNumberOfMessages
```

Messages that reached the DLQ are not automatically restored by fixing IAM permissions.

Review failed messages separately before redriving them.

### Recovery Checklist

- [ ] Pipe configuration inspected.
- [ ] IAM policy restored.
- [ ] Lambda invocation succeeds.
- [ ] New messages process successfully.
- [ ] Source queue backlog is decreasing.
- [ ] Pipe logs show successful executions.
- [ ] DLQ has been inspected.
- [ ] Incident evidence has been saved.

---

## 25. Validate CloudWatch Metrics

CloudWatch provides metrics useful for understanding pipe activity and failures.

Inspect available pipe metrics:

```bash
aws cloudwatch list-metrics \
  --namespace AWS/EventBridge/Pipes
```

Useful metrics include:

| Metric | Purpose |
|---|---|
| ExecutionFailed | Failed pipe executions |
| ExecutionSucceeded | Successful executions |
| TargetStageFailed | Failures during the target stage |
| TargetStageSucceeded | Successful target-stage processing |
| TargetStageDuration | Target-stage processing latency |

Metric availability and dimensions depend on the supported configuration.

Inspect available dimensions before building alarms.

### Check SQS Backlog

```bash
aws cloudwatch list-metrics \
  --namespace AWS/SQS \
  --metric-name ApproximateNumberOfMessagesVisible
```

For production monitoring, consider alarms on:

- Persistent processing failures.
- Target invocation failures.
- Growing source queue backlog.
- Increasing age of the oldest message.
- DLQ message accumulation.
- Unexpectedly low successful processing volume.

A single metric is rarely enough to diagnose the complete problem.

---

## 26. Advanced Troubleshooting Scenarios

### Scenario A — Pipe Is Stopped

Possible causes:

- Manual stop.
- Source access failure.
- Configuration issue.
- Service-specific error.

Investigation:

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME"
```

Examine:

```text
CurrentState
DesiredState
StateReason
```

### Scenario B — Incorrect Event Filtering

Symptom:

The pipe is running, but expected messages do not reach the target.

Possible cause:

The event filtering pattern does not match the input message.

Investigation:

```bash
aws pipes describe-pipe \
  --name "$PIPE_NAME" \
  --query SourceParameters
```

Inspect `FilterCriteria`.

Remember that messages filtered out by a pipe are not necessarily processing failures.

For an SQS source, filtered messages can be removed from the source queue.

### Scenario C — Lambda Application Error

Symptom:

Lambda is invoked, but application processing fails.

Investigation:

```bash
aws logs tail \
  "/aws/lambda/$FUNCTION_NAME" \
  --since 30m
```

Possible causes:

- Unhandled exception.
- Invalid event structure.
- Missing environment variable.
- Downstream connection failure.
- Function timeout.

### Scenario D — Insufficient SQS Permission

Possible missing permissions:

```text
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:GetQueueAttributes
```

Remediation:

Restore the required access to the source queue.

### Scenario E — SQS Visibility Timeout Too Short

A short visibility timeout can contribute to repeated processing when the target takes longer than expected.

AWS recommends setting the visibility timeout to at least six times the combined enrichment and target runtime for EventBridge Pipes SQS sources.

### Scenario F — KMS Permission Failure

If the source queue uses a customer-managed KMS key, the pipe execution role may also require `kms:Decrypt`.

Verify both IAM permissions and the KMS key policy.

---

## 27. Security Engineering Considerations

### Least Privilege

Grant EventBridge Pipes only the permissions required for its specific source and target.

Avoid policies such as:

```json
{
  "Effect": "Allow",
  "Action": "*",
  "Resource": "*"
}
```

### Execution Role Isolation

Use a dedicated role for each pipe or narrowly scoped integration.

Do not reuse broad administrative roles.

### Sensitive Logging

Execution logs can contain:

- Message payloads.
- Request information.
- Response information.
- Error details.

Avoid storing secrets or unnecessary personal information in execution logs.

Use appropriate retention settings and restrict log access.

### IAM Change Management

Before deploying IAM changes:

1. Review the policy difference.
2. Validate required permissions.
3. Run automated policy checks.
4. Deploy through an approved pipeline.
5. Execute an end-to-end smoke test.
6. Monitor the first deployment window.

### Data Protection

For production applications, evaluate:

- SQS encryption.
- Lambda environment encryption.
- CloudWatch Logs encryption.
- KMS key policies.
- Access controls.
- Audit logging.

---

## 28. Production Reliability Improvements

### Retry Strategy

Use appropriate retry behavior and queue visibility timeout settings.

Avoid creating retry loops that overwhelm downstream services.

### Dead-Letter Queues

Configure an SQS DLQ for failed source messages.

Monitor DLQ depth and investigate messages before redriving.

### Idempotency

SQS standard queues use at-least-once delivery.

Applications must safely handle possible duplicate messages.

Example:

```text
Order ID: ORDER-1001

First Processing:
Order recorded successfully

Repeated Processing:
Recognize existing order
Avoid duplicate charge
```

### Observability

Track:

```text
Source Queue Depth
      +
Pipe Execution Failures
      +
Target Invocation Failures
      +
Lambda Application Errors
      +
DLQ Message Count
```

### Infrastructure as Code

Production configurations should be managed through Terraform or another approved IaC tool.

Use version-controlled IAM policies and automated tests.

### Failure Testing

Regularly test controlled failures such as:

- Missing target permission.
- Invalid target configuration.
- Lambda timeout.
- SQS source access failure.
- Poison messages.
- Downstream throttling.

---

## 29. Cost Considerations

This lab uses:

- Amazon EventBridge Pipes
- Amazon SQS
- AWS Lambda
- Amazon CloudWatch Logs
- IAM

Possible charges include:

- EventBridge Pipes processing.
- SQS requests.
- Lambda requests and execution duration.
- CloudWatch Logs ingestion and storage.
- Applicable data transfer and KMS usage.

IAM roles and policies do not have separate IAM usage charges.

Actual cost depends on usage, account pricing, AWS Region, and applicable free-tier benefits.

### Cost Control

- Use small test messages.
- Keep Lambda execution short.
- Avoid unnecessary retries.
- Limit diagnostic logging retention.
- Monitor DLQ accumulation.
- Delete all lab resources afterward.

---

## 30. Cleanup

Only delete resources created for this lab.

### Step 1 — Delete the Pipe

```bash
aws pipes delete-pipe \
  --name "$PIPE_NAME"
```

Check deletion:

```bash
aws pipes list-pipes \
  --name-prefix "$PIPE_NAME"
```

Continue only after the lab pipe no longer exists.

### Step 2 — Delete Lambda Function

```bash
aws lambda delete-function \
  --function-name "$FUNCTION_NAME"
```

### Step 3 — Delete SQS Queues

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL"
```

```bash
aws sqs delete-queue \
  --queue-url "$DLQ_URL"
```

### Step 4 — Delete CloudWatch Log Groups

```bash
aws logs delete-log-group \
  --log-group-name "$PIPE_LOG_GROUP"
```

```bash
aws logs delete-log-group \
  --log-group-name "/aws/lambda/$FUNCTION_NAME"
```

### Step 5 — Delete Pipe IAM Policy

```bash
aws iam delete-role-policy \
  --role-name "$PIPE_ROLE_NAME" \
  --policy-name "$POLICY_NAME"
```

### Step 6 — Delete Pipe IAM Role

```bash
aws iam delete-role \
  --role-name "$PIPE_ROLE_NAME"
```

### Step 7 — Detach Lambda IAM Policy

```bash
aws iam detach-role-policy \
  --role-name "$LAMBDA_ROLE_NAME" \
  --policy-arn \
    arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
```

### Step 8 — Delete Lambda IAM Role

```bash
aws iam delete-role \
  --role-name "$LAMBDA_ROLE_NAME"
```

### Step 9 — Verify Cleanup

```bash
aws pipes list-pipes \
  --name-prefix "$PIPE_NAME"
```

```bash
aws lambda list-functions \
  --query \
    "Functions[?FunctionName=='$FUNCTION_NAME'].FunctionName"
```

```bash
aws sqs list-queues \
  --queue-name-prefix "$LAB_PREFIX"
```

Confirm that all lab resources have been removed.

Keep local README, policies, and sanitized evidence for documentation.

---

## 31. Incident Resolution Report

### Problem

An EventBridge Pipe could not invoke an AWS Lambda target.

### Impact

Messages accumulated in the source queue and event processing was interrupted.

### Root Cause

An IAM policy update removed the execution role's `lambda:InvokeFunction` permission.

### Investigation

Engineers examined:

- Pipe state and configuration.
- Source queue message counts.
- EventBridge Pipes execution logs.
- Lambda execution logs.
- IAM execution role permissions.
- IAM policy simulation results.

### Resolution

The missing invocation permission was restored using the previously working IAM policy.

### Verification

The team confirmed:

- Successful Lambda target invocation.
- Successful processing of a new test message.
- A healthy running pipe.
- Source queue backlog recovery.
- No continuing target authorization failures.

### Prevention

Introduce:

- IAM policy regression tests.
- Post-deployment integration tests.
- Pipe execution failure monitoring.
- DLQ monitoring.
- Least-privilege role reviews.
- Version-controlled infrastructure.

---

## 32. Interview Questions and Answers

### Q1. What is Amazon EventBridge Pipes?

EventBridge Pipes is a managed integration service that connects supported event sources with targets.

It can optionally filter, enrich, and transform events.

### Q2. What is the difference between EventBridge Rules and Pipes?

Rules match events on an EventBridge event bus or a schedule and route them to targets.

Pipes connect a supported source directly to a target and can provide filtering, transformation, and enrichment.

### Q3. Why would an EventBridge Pipe fail to invoke Lambda?

Possible causes include:

- Missing IAM permission.
- Invalid target configuration.
- Lambda service errors.
- Lambda throttling.
- Application execution failures.

### Q4. Which permission is required to invoke Lambda?

```text
lambda:InvokeFunction
```

The execution role must be authorized to invoke the specified target.

### Q5. What permissions are required for an SQS source?

```text
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:GetQueueAttributes
```

Additional permissions may be needed for customer-managed encryption keys.

### Q6. Does a RUNNING pipe guarantee successful processing?

No.

The pipe can be running while target invocation or application processing is failing.

Inspect execution metrics and logs.

### Q7. What happens when SQS messages fail processing?

Messages generally become available again after their visibility timeout.

After repeated failures, the source queue's redrive policy can move them to a DLQ.

### Q8. How do you troubleshoot an EventBridge Pipe?

1. Check its current state and state reason.
2. Verify source messages.
3. Inspect source parameters.
4. Review execution logs.
5. Check target configuration.
6. Validate IAM permissions.
7. Investigate target application logs.
8. Fix the issue and verify processing.

### Q9. What is the difference between a source queue DLQ and a pipe DLQ?

An SQS source queue DLQ retains messages that repeatedly fail processing.

A pipe DLQ serves a different purpose and can be used for supported asynchronous invocation failure handling.

### Q10. Why is idempotency important?

Messages may be delivered more than once.

Idempotent processing prevents repeated deliveries from creating unintended side effects.

### Q11. How can you prevent IAM-related failures?

Use:

- Least-privilege policies.
- Infrastructure as Code.
- IAM policy validation.
- Automated integration tests.
- Deployment reviews.
- CloudWatch monitoring.

### Q12. What would you check first during a production incident?

I would inspect the pipe's state and execution logs, then determine whether the failure happened at the source, enrichment, or target stage.

For a target authorization failure, I would review the execution role and recent IAM changes.

---

## 33. Skills Demonstrated

### AWS Cloud Engineering

- Amazon EventBridge Pipes
- Amazon SQS
- AWS Lambda
- AWS IAM
- Amazon CloudWatch
- AWS CLI
- Event-driven architecture

### Cloud Security Engineering

- IAM least privilege
- Authorization troubleshooting
- Secure service integration
- Audit logging
- Policy regression analysis
- Production incident investigation

### Reliability Engineering

- Fault injection
- Retry analysis
- Queue backlog investigation
- Dead-letter queues
- Idempotent processing
- Recovery verification
- Root cause analysis

---

## 34. Final Takeaways

This lab demonstrates an important production troubleshooting principle:

**A correctly configured event pipeline can fail because of a single missing IAM permission.**

EventBridge Pipes depends on several components working together:

```text
SQS Source
    |
    v
EventBridge Pipe
    |
    v
IAM Execution Role
    |
    v
Lambda Target
    |
    v
Successful Processing
```

When processing fails, investigate each component independently.

Do not assume that a RUNNING pipe means the complete pipeline is healthy.

Use execution logs, IAM validation, queue metrics, and end-to-end verification to isolate and resolve the problem.

### Official AWS Documentation

- https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-error-troubleshooting.html
- https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-permissions.html
- https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-sqs.html
- https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-pipes-logs.html
- https://docs.aws.amazon.com/cli/latest/reference/pipes/create-pipe.html

---

**Lab Status:** Documentation Complete

**Difficulty:** Intermediate

**Focus:** AWS Cloud Engineering, Cloud Security, and Production Troubleshooting
