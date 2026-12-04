# Lab 05 — Amazon EventBridge to Lambda Permission Error

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to troubleshoot an Amazon EventBridge rule that cannot invoke an AWS Lambda function because the required resource-based permission is missing.

Amazon EventBridge routes events from AWS services and applications to targets, including Lambda, SQS, SNS, and Step Functions.

A successful `PutEvents` response and a matching EventBridge rule do not guarantee that Lambda is invoked.

In production, EventBridge-to-Lambda failures may result from:

- Missing Lambda resource-based permissions.
- Incorrect EventBridge rule ARNs.
- Wrong Lambda function ARNs or aliases.
- Deleted or unavailable target functions.
- Incorrect EventBridge target configuration.
- Missing execution-role permissions for Lambda application operations.
- Lambda throttling or runtime errors.
- Misconfigured retry policies and dead-letter queues.

This lab focuses specifically on a missing **`lambda:InvokeFunction` permission**.

We create a custom EventBridge event bus, configure an enabled rule, deploy a Python Lambda function, and attach a diagnostic SQS dead-letter queue.

We first publish a security finding and verify that Lambda processes it successfully.

Next, we deliberately remove the Lambda resource-based policy statement that allows EventBridge to invoke the function.

EventBridge continues accepting events, and the rule remains enabled with a matching event pattern. However, EventBridge can no longer invoke Lambda.

We investigate the problem using AWS CLI, Lambda resource-based policies, CloudWatch Logs, EventBridge metrics, and DLQ error attributes.

Finally, we restore the missing permission, verify recovery, and clean up the lab infrastructure.

**Key Learning Outcome:** A Lambda execution role and a Lambda resource-based invocation policy serve different purposes. EventBridge target authorization must be investigated independently of Lambda application permissions.

---

## 01. Incident Metadata

| Item | Value |
|---|---|
| Incident ID | INC-EB-005 |
| Lab | EventBridge to Lambda Permission Error |
| Difficulty | Intermediate |
| Primary AWS Service | Amazon EventBridge |
| Target Service | AWS Lambda |
| Diagnostic Service | Amazon SQS |
| Monitoring | Amazon CloudWatch |
| Security | AWS IAM |
| Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, Python, jq, zip |
| Event Bus | `eb-lab05-security-bus` |
| EventBridge Rule | `eb-lab05-security-rule` |
| Lambda Function | `eb-lab05-security-processor` |
| Lambda Execution Role | `eb-lab05-lambda-execution-role` |
| DLQ | `eb-lab05-eventbridge-dlq` |
| Target ID | `SecurityProcessorTarget` |
| Permission Statement | `AllowEventBridgeLab05` |
| Event Source | `com.lab05.security` |
| Detail Type | `SecurityFinding` |
| Baseline Event | FIND-5001 |
| Fault Event | FIND-5002 |
| Recovery Event | FIND-5003 |
| Fault | Remove Lambda invocation permission |
| Expected Failure | Authorization denied |
| Root Cause | Missing Lambda resource-based permission |
| Remediation | `aws lambda add-permission` |
| Project Tag | `EventBridge-Troubleshooting-Lab05` |

**Incident category:** Serverless Integration Authorization Failure

**Business impact:** Security findings no longer reach the Lambda processing service.

---

## 02. Learning Objectives

This lab covers:

1. EventBridge event buses.
2. EventBridge rules.
3. Event pattern matching.
4. EventBridge targets.
5. AWS Lambda integrations.
6. Python Lambda handlers.
7. Lambda execution roles.
8. Lambda resource-based policies.
9. IAM trust policies.
10. `events.amazonaws.com`.
11. `lambda.amazonaws.com`.
12. `lambda:InvokeFunction`.
13. `aws:SourceArn`.
14. EventBridge `PutEvents`.
15. EventBridge `PutTargets`.
16. Lambda `AddPermission`.
17. Lambda `RemovePermission`.
18. Lambda `GetPolicy`.
19. EventBridge target DLQs.
20. SQS resource policies.
21. CloudWatch Logs.
22. CloudWatch EventBridge metrics.
23. EventId correlation.
24. Controlled fault injection.
25. Incident evidence collection.
26. Root cause investigation.
27. Five Whys analysis.
28. Least-privilege remediation.
29. Production monitoring and security.
30. Resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

A security-monitoring application publishes findings into a custom EventBridge event bus.

An EventBridge rule matches security events and invokes a Lambda function.

The Lambda function processes the finding and writes structured information to CloudWatch Logs.

### Expected Behavior

When a security event is published:

```json
{
  "source": "com.lab05.security",
  "detail-type": "SecurityFinding",
  "detail": {
    "finding_id": "FIND-5001",
    "severity": "MEDIUM",
    "phase": "BASELINE"
  }
}
```

EventBridge should match the event and invoke Lambda.

### Production Incident

During a permissions cleanup, an engineer removes the Lambda resource-based policy statement authorizing the EventBridge rule.

The Lambda function remains active.

The Lambda execution role continues to permit CloudWatch logging.

The EventBridge rule remains enabled.

However, EventBridge loses permission to invoke Lambda.

### Observable Symptoms

- PutEvents succeeds.
- The EventBridge rule remains ENABLED.
- The event pattern matches.
- Lambda remains Active.
- The Lambda target ARN is correct.
- The EventBridge invocation permission is missing.
- Lambda does not execute for the fault event.
- EventBridge may record a failed invocation.
- The target DLQ can receive authorization failure diagnostics.

### Potential Business Impact

- Missed security findings.
- Delayed incident response.
- Interrupted security automation.
- Failed event-driven applications.
- Missing compliance monitoring events.
- Reduced detection coverage.

---

## 04. Architecture

### Healthy Architecture

```text
            Security Monitoring Application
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
                SecurityFinding Match
                         |
                         v
               Lambda Resource Policy
              lambda:InvokeFunction
                      ALLOWED
                         |
                         v
                   AWS Lambda
                         |
                         v
                  CloudWatch Logs
                         |
                         v
                FIND-5001 Processed
```

### Faulty Architecture

```text
                 Security Application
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
               Lambda Resource Policy
                  Permission Removed
                         |
                         X
                 Lambda Invocation
                         |
                         v
                 Target Failure
                         |
                         v
               EventBridge SQS DLQ
                         |
                         v
                Error Diagnostics
```

### Recovery Architecture

```text
                 EventBridge Rule
                         |
                         v
               Lambda Permission Restored
                         |
                         v
                Lambda Invocation
                         |
                         v
                  CloudWatch Logs
                         |
                         v
                FIND-5003 Processed
```

---

## 05. EventBridge-to-Lambda Integration Concepts

Amazon EventBridge matches incoming events against configured rules.

When a matching event is found, EventBridge invokes the associated target.

For Lambda targets, EventBridge can use permissions granted through the Lambda resource-based policy.

### Processing Stages

```text
1. Publish event
        |
        v
2. Event bus accepts event
        |
        v
3. Rule matches event
        |
        v
4. EventBridge invokes target
        |
        v
5. Lambda execution starts
        |
        v
6. Lambda application processes event
        |
        v
7. CloudWatch records application logs
```

Each stage should be investigated separately.

### Comparison With Previous Labs

| Lab | Failure stage |
|---|---|
| 01 — Rule Not Triggering | Disabled rule |
| 02 — Incorrect Event Pattern | Event does not match |
| 03 — Target Invocation Failure | Incorrect target ARN |
| 04 — Schedule Failure | Scheduler execution role |
| 05 — Lambda Permission Error | Lambda invocation authorization |

---

## 06. Lambda Execution Role vs. Resource-Based Policy

These are different AWS authorization mechanisms.

### Lambda Execution Role

The execution role is assumed by the Lambda service when the function runs.

Example permissions:

```text
logs:CreateLogGroup
logs:CreateLogStream
logs:PutLogEvents
```

The execution role determines what the Lambda function can access.

### Lambda Resource-Based Policy

The resource-based policy determines which principals may invoke the function.

For our EventBridge rule:

```text
Principal = events.amazonaws.com

Action = lambda:InvokeFunction

SourceArn = EventBridge rule ARN
```

### Comparison

| Feature | Execution Role | Resource-Based Policy |
|---|---|---|
| Purpose | Lambda's AWS access | Function invocation access |
| Trusted principal | lambda.amazonaws.com | events.amazonaws.com |
| Example action | logs:PutLogEvents | lambda:InvokeFunction |
| Configured through | IAM role | Lambda permissions API |
| Used in this incident | Remains correct | Permission removed |

### Critical Lesson

Adding CloudWatch Logs permissions to the Lambda execution role does not grant EventBridge permission to invoke Lambda.

---

## 07. IAM Principals and Least Privilege

### Lambda Service Principal

```text
lambda.amazonaws.com
```

Used by the Lambda execution role's trust policy.

### EventBridge Service Principal

```text
events.amazonaws.com
```

Used in the Lambda function's resource-based invocation permission.

### Source ARN Restriction

Use the exact EventBridge rule ARN:

```text
arn:aws:events:us-east-1:ACCOUNT_ID:rule/eb-lab05-security-bus/eb-lab05-security-rule
```

Restricting a Lambda invocation statement to a specific rule reduces the risk of unrelated rules invoking the function.

### Least-Privilege Principle

Grant only:

```text
lambda:InvokeFunction
```

for the intended EventBridge source instead of broadly authorizing unrelated AWS resources.

---

## 08. Understanding the Diagnostic DLQ

A dead-letter queue captures eligible events that EventBridge cannot deliver successfully to its target.

We use a Standard SQS queue for this purpose.

### DLQ Workflow

```text
EventBridge Rule
       |
       v
Lambda Target
       |
   +---+---+
   |       |
Success  Failure
   |       |
   v       v
Lambda   Retry Handling
           |
           v
        SQS DLQ
           |
           v
     Error Inspection
```

### Diagnostic Attributes

EventBridge DLQ messages may contain:

| Attribute | Purpose |
|---|---|
| ERROR_CODE | Delivery error classification |
| ERROR_MESSAGE | Error details |
| RULE_ARN | Matching EventBridge rule |
| TARGET_ARN | Failed target |
| RETRY_ATTEMPTS | Retry information |
| EXHAUSTED_RETRY_CONDITION | Retry termination details |

### Expected Authorization Failure

A missing Lambda resource-based permission can produce an authorization error such as:

```text
NO_PERMISSIONS
```

Always use the actual error reported by AWS as the source of incident evidence.

### Important Distinction

The EventBridge target DLQ is not the same as a Lambda asynchronous invocation DLQ.

In this lab, the failure occurs before Lambda successfully accepts the invocation.

---

## 09. Prerequisites and Safety

### Tools

- AWS CLI v2.
- WSL2 Ubuntu.
- Bash.
- Python 3.
- jq.
- zip.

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

lambda:CreateFunction
lambda:GetFunction
lambda:GetFunctionConfiguration
lambda:GetPolicy
lambda:AddPermission
lambda:RemovePermission
lambda:DeleteFunction
lambda:ListTags

iam:CreateRole
iam:GetRole
iam:PassRole
iam:AttachRolePolicy
iam:DetachRolePolicy
iam:DeleteRole
iam:ListRoleTags

sqs:CreateQueue
sqs:GetQueueUrl
sqs:GetQueueAttributes
sqs:SetQueueAttributes
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:ListQueueTags
sqs:DeleteQueue

logs:DescribeLogGroups
logs:FilterLogEvents
logs:DeleteLogGroup

cloudwatch:GetMetricStatistics
```

These are relevant actions, not a complete IAM policy.

### Safety Rules

- Work only in the dedicated lab environment.
- Never remove permissions from production Lambda functions.
- Verify the AWS account and Region.
- Do not publish real security findings containing sensitive information.
- Save the healthy Lambda policy before modifying it.
- Keep generated evidence out of public Git repositories.
- Preserve failure evidence before cleanup.
- Delete unused resources after the lab.

---

## 10. Prepare the WSL2 Ubuntu Environment

### Step 1 — Create the lab folder

```bash
cd ~/aws-eventbridge-troubleshooting-labs

mkdir -p 05-eventbridge-to-lambda-permission-error

cd 05-eventbridge-to-lambda-permission-error

mkdir -p evidence
```

### Step 2 — Verify installed tools

```bash
aws --version

python3 --version

jq --version

zip -v | head -n 2

aws sts get-caller-identity
```

### Step 3 — Install missing tools

```bash
sudo apt update

sudo apt install -y jq zip python3
```

### Step 4 — Configure environment variables

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

export ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

export BUS_NAME="eb-lab05-security-bus"
export RULE_NAME="eb-lab05-security-rule"

export FUNCTION_NAME="eb-lab05-security-processor"
export ROLE_NAME="eb-lab05-lambda-execution-role"

export DLQ_NAME="eb-lab05-eventbridge-dlq"

export TARGET_ID="SecurityProcessorTarget"
export STATEMENT_ID="AllowEventBridgeLab05"

export PROJECT_TAG="EventBridge-Troubleshooting-Lab05"

export BUS_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:event-bus/${BUS_NAME}"

export RULE_ARN="arn:aws:events:${AWS_REGION}:${ACCOUNT_ID}:rule/${BUS_NAME}/${RULE_NAME}"

export FUNCTION_ARN="arn:aws:lambda:${AWS_REGION}:${ACCOUNT_ID}:function:${FUNCTION_NAME}"

export ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/${ROLE_NAME}"

export DLQ_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${DLQ_NAME}"

export LOG_GROUP="/aws/lambda/${FUNCTION_NAME}"
```

### Step 5 — Verify variables

```bash
echo "$ACCOUNT_ID"
echo "$BUS_ARN"
echo "$RULE_ARN"
echo "$FUNCTION_ARN"
echo "$ROLE_ARN"
echo "$DLQ_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Private AWS evidence
evidence/

# Deployment packages
*.zip

# Generated account-specific configuration
dlq-policy.json
dlq-attributes.json
target.json
lab05-resources.env

# Environment and secrets
.env
.env.*
*.pem
*.key
*.log

# Python
__pycache__/
*.pyc
.venv/
EOF
```

---

## 11. Verify Existing Resources

Before creating resources, verify that their names are available.

### Check event bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Check Lambda

```bash
aws lambda get-function \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION"
```

### Check IAM role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME"
```

### Check DLQ

```bash
aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --region "$AWS_REGION"
```

For a fresh exercise, these should return resource-not-found responses.

If a resource exists, verify ownership before proceeding.

---

## 12. Create the Custom EventBridge Bus

### Step 1 — Create the bus

```bash
aws events create-event-bus \
  --name "$BUS_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/bus-created.json
```

### Step 2 — Describe the bus

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/bus-baseline.json
```

### Step 3 — Verify its ARN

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

The custom EventBridge bus is ready to receive security events.

---

## 13. Create the Lambda Execution Role

### Step 1 — Create `lambda-trust-policy.json`

```bash
cat > lambda-trust-policy.json <<'EOF'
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

### Step 2 — Create the IAM role

```bash
aws iam create-role \
  --role-name "$ROLE_NAME" \
  --assume-role-policy-document file://lambda-trust-policy.json \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  > evidence/role-created.json
```

### Step 3 — Attach logging permissions

```bash
aws iam attach-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-arn \
    arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
```

### Step 4 — Verify role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME" \
  > evidence/role-baseline.json
```

### Step 5 — Inspect trust

```bash
jq '.Role.AssumeRolePolicyDocument' \
  evidence/role-baseline.json
```

### Expected Result

The role trusts `lambda.amazonaws.com` and has basic CloudWatch Logs permissions.

### Important

The role does not by itself authorize EventBridge to invoke Lambda.

---

## 14. Create the Python Lambda Function

### Step 1 — Create `lambda_function.py`

```python
import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    detail = event.get("detail", {})

    finding_id = detail.get("finding_id", "UNKNOWN")
    severity = detail.get("severity", "UNKNOWN")
    phase = detail.get("phase", "UNKNOWN")

    logger.info(
        "Processed security finding: %s",
        json.dumps({
            "finding_id": finding_id,
            "severity": severity,
            "phase": phase,
            "event_id": event.get("id"),
            "event_source": event.get("source"),
            "request_id": context.aws_request_id
        })
    )

    return {
        "statusCode": 200,
        "finding_id": finding_id,
        "status": "PROCESSED"
    }
```

### Application Behavior

The Lambda function:

1. Receives the EventBridge event.
2. Extracts the finding ID.
3. Extracts severity and phase.
4. Logs structured event information.
5. Returns a processing result.

No external API or database is required.

### Step 2 — Package the function

```bash
zip -j lambda-function.zip lambda_function.py
```

### Step 3 — Create Lambda

```bash
aws lambda create-function \
  --function-name "$FUNCTION_NAME" \
  --runtime python3.13 \
  --handler lambda_function.lambda_handler \
  --role "$ROLE_ARN" \
  --zip-file fileb://lambda-function.zip \
  --timeout 10 \
  --memory-size 128 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/lambda-created.json
```

A newly created IAM role can require propagation before Lambda accepts it. If role assumption fails, verify the trust policy and retry the creation after IAM becomes consistent.

### Step 4 — Verify function readiness

```bash
aws lambda wait function-active-v2 \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION"
```

### Step 5 — Describe Lambda

```bash
aws lambda get-function-configuration \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/lambda-baseline.json
```

### Step 6 — Verify Active state

```bash
jq -e \
  --arg arn "$FUNCTION_ARN" '
  .FunctionArn == $arn
  and .State == "Active"
' evidence/lambda-baseline.json
```

Expected:

```text
true
```

---

## 15. Create the EventBridge Rule

### Step 1 — Create `event-pattern.json`

```bash
cat > event-pattern.json <<'EOF'
{
  "source": ["com.lab05.security"],
  "detail-type": ["SecurityFinding"]
}
EOF
```

### Step 2 — Validate JSON

```bash
jq . event-pattern.json
```

### Step 3 — Create rule

```bash
aws events put-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --event-pattern file://event-pattern.json \
  --state ENABLED \
  --description "Lab 05 security event processing" \
  --region "$AWS_REGION" \
  > evidence/rule-created.json
```

### Step 4 — Verify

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

An enabled rule exists and matches events from `com.lab05.security` with detail type `SecurityFinding`.

---

## 16. Create the Diagnostic SQS DLQ

### Step 1 — Create queue

```bash
aws sqs create-queue \
  --queue-name "$DLQ_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/dlq-created.json
```

### Step 2 — Retrieve queue URL

```bash
export DLQ_URL=$(aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 3 — Create DLQ resource policy

```bash
jq -n \
  --arg dlq "$DLQ_ARN" \
  --arg rule "$RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowEventBridgeLab05DLQ",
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

### Step 4 — Generate queue attributes

```bash
jq -n \
  --arg policy "$(jq -c . dlq-policy.json)" \
  '{Policy:$policy}' > dlq-attributes.json
```

### Step 5 — Apply the resource policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attributes file://dlq-attributes.json \
  --region "$AWS_REGION"
```

### Step 6 — Verify queue and policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names QueueArn Policy \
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

### Security Finding

The DLQ resource policy permits the specified EventBridge rule to send failed delivery records.

---

## 17. Grant EventBridge Permission to Invoke Lambda

### Step 1 — Add invocation permission

```bash
aws lambda add-permission \
  --function-name "$FUNCTION_NAME" \
  --statement-id "$STATEMENT_ID" \
  --action lambda:InvokeFunction \
  --principal events.amazonaws.com \
  --source-arn "$RULE_ARN" \
  --region "$AWS_REGION" \
  > evidence/lambda-permission-created.json
```

### Step 2 — Retrieve Lambda resource policy

```bash
aws lambda get-policy \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/lambda-policy-baseline.json
```

### Step 3 — Inspect

```bash
jq -r '.Policy' \
  evidence/lambda-policy-baseline.json | jq .
```

### Step 4 — Validate permission

```bash
jq -r '.Policy' \
  evidence/lambda-policy-baseline.json |
jq -e \
  --arg sid "$STATEMENT_ID" \
  --arg rule "$RULE_ARN" '
  [
    .Statement[]
    | select(
        .Sid == $sid
        and .Principal.Service == "events.amazonaws.com"
        and .Action == "lambda:InvokeFunction"
        and .Condition.ArnLike["AWS:SourceArn"] == $rule
      )
  ]
  | length == 1
'
```

Expected:

```text
true
```

### Permission Summary

```text
Service Principal: events.amazonaws.com

Action: lambda:InvokeFunction

Resource: Lab 05 Lambda Function

SourceArn: Lab 05 EventBridge Rule
```

### Healthy Authorization

```text
EventBridge Rule
       |
       v
Lambda Resource-Based Policy
       |
       v
Permission Granted
       |
       v
Lambda Invocation Allowed
```

---

## 18. Attach Lambda as the Rule Target

### Step 1 — Generate target configuration

```bash
jq -n \
  --arg id "$TARGET_ID" \
  --arg lambda "$FUNCTION_ARN" \
  --arg dlq "$DLQ_ARN" \
  '[{
    Id: $id,
    Arn: $lambda,
    DeadLetterConfig: {
      Arn: $dlq
    },
    RetryPolicy: {
      MaximumRetryAttempts: 0,
      MaximumEventAgeInSeconds: 60
    }
  }]' > target.json
```

### Step 2 — Register Lambda target

```bash
aws events put-targets \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --targets file://target.json \
  --region "$AWS_REGION" \
  > evidence/targets-created.json
```

### Step 3 — Check failed entries

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/targets-created.json
```

Expected:

```text
true
```

### Step 4 — Retrieve rule targets

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/targets-baseline.json
```

### Step 5 — Verify Lambda and DLQ ARNs

```bash
jq -e \
  --arg lambda "$FUNCTION_ARN" \
  --arg dlq "$DLQ_ARN" '
  [
    .Targets[]
    | select(
        .Id == "SecurityProcessorTarget"
        and .Arn == $lambda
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

### Healthy Architecture Ready

```text
Custom Event Bus
       |
       v
Enabled EventBridge Rule
       |
       v
Matching Security Event
       |
       v
Lambda Target
       |
       v
Resource Policy Allows Invocation
       |
       v
Python Lambda Handler
       |
       v
CloudWatch Logs
```

---

## 19. Healthy Baseline — FIND-5001

### Step 1 — Create baseline event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab05.security",
    DetailType: "SecurityFinding",
    Detail: ({
      finding_id: "FIND-5001",
      severity: "MEDIUM",
      phase: "BASELINE"
    } | tojson),
    EventBusName: $bus
  }]' > baseline-event.json
```

### Step 2 — Publish

```bash
aws events put-events \
  --entries file://baseline-event.json \
  --region "$AWS_REGION" \
  > evidence/baseline-publish.json
```

### Step 3 — Verify acceptance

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

### Step 4 — Inspect Lambda logs

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --filter-pattern '"FIND-5001"' \
  --region "$AWS_REGION" \
  > evidence/baseline-lambda-logs.json
```

The log group may not be immediately available after the first invocation. Confirm the Lambda function and EventBridge permissions, then repeat the query if necessary.

### Step 5 — Verify processing

```bash
jq -e '
  [
    .events[]?
    | select(.message | contains("FIND-5001"))
  ]
  | length > 0
' evidence/baseline-lambda-logs.json
```

Expected:

```text
true
```

### Step 6 — Inspect the log event

```bash
jq -r '.events[]?.message' \
  evidence/baseline-lambda-logs.json
```

### Example Application Log

```text
Processed security finding: {
  "finding_id": "FIND-5001",
  "severity": "MEDIUM",
  "phase": "BASELINE",
  "event_source": "com.lab05.security"
}
```

The actual log includes the EventBridge event ID and Lambda request ID.

### Baseline Results

| Check | Expected |
|---|---|
| Event bus | Available |
| Rule state | ENABLED |
| Pattern | Correct |
| Lambda | Active |
| Target | Attached |
| Lambda resource policy | Correct |
| Lambda execution role | Correct |
| PutEvents | Successful |
| FIND-5001 | Processed |
| CloudWatch logs | Present |

**Do not proceed until FIND-5001 appears in the Lambda logs.**

---

## 20. Fault Injection — Remove Lambda Permission

### Objective

Remove only the Lambda resource-based permission authorizing EventBridge invocation.

Do not change the function code, execution role, event pattern, or target.

### Step 1 — Save healthy resource policy

```bash
aws lambda get-policy \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/lambda-policy-before-fault.json
```

### Step 2 — Remove permission

```bash
aws lambda remove-permission \
  --function-name "$FUNCTION_NAME" \
  --statement-id "$STATEMENT_ID" \
  --region "$AWS_REGION"
```

### Step 3 — Inspect policy after removal

```bash
aws lambda get-policy \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/lambda-policy-after-fault.json
```

If no Lambda resource-based policy remains, `GetPolicy` can return `ResourceNotFoundException`.

That is an expected possible result after removing the function's only permission statement. The command may leave an empty output file.

### Step 4 — Verify target is still attached

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/targets-during-fault.json
```

```bash
jq -e \
  --arg arn "$FUNCTION_ARN" '
  [
    .Targets[]
    | select(.Arn == $arn)
  ]
  | length == 1
' evidence/targets-during-fault.json
```

Expected:

```text
true
```

### Step 5 — Verify rule remains enabled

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
EventBridge Rule: ENABLED
       |
       v
Pattern: Correct
       |
       v
Lambda Target: Present
       |
       v
Lambda Invocation Permission: REMOVED
       |
       X
Lambda Execution
```

### Important

Lambda policy changes may take time to propagate. Confirm the policy change before conducting the fault-phase test.

---

## 21. Reproduce the Incident — FIND-5002

### Step 1 — Create the fault event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab05.security",
    DetailType: "SecurityFinding",
    Detail: ({
      finding_id: "FIND-5002",
      severity: "HIGH",
      phase: "FAULT"
    } | tojson),
    EventBusName: $bus
  }]' > fault-event.json
```

### Step 2 — Record incident start

```bash
export FAULT_TIME=$(date -u '+%Y-%m-%dT%H:%M:%SZ')

printf '%s\n' "$FAULT_TIME" \
  > evidence/fault-start.txt
```

### Step 3 — Publish fault event

```bash
aws events put-events \
  --entries file://fault-event.json \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json
```

### Step 4 — Verify publication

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
export FAULT_EVENT_ID=$(jq -r \
  '.Entries[0].EventId' \
  evidence/fault-publish.json)

echo "$FAULT_EVENT_ID"
```

### Step 6 — Query Lambda application logs

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --filter-pattern '"FIND-5002"' \
  --region "$AWS_REGION" \
  > evidence/fault-lambda-logs.json
```

### Step 7 — Inspect results

```bash
jq '.events' \
  evidence/fault-lambda-logs.json
```

### Expected Observation

No Lambda application log for `FIND-5002` after the permission removal becomes effective.

### Why?

EventBridge's request is unauthorized before the Lambda handler executes.

### Important Evidence Limitation

Missing Lambda logs alone are insufficient to prove an invocation authorization failure.

Investigate the resource policy, EventBridge DLQ, and invocation metrics.

---

## 22. Investigate the EventBridge DLQ

### Step 1 — Receive failed events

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

If no message appears, repeat the receive operation after confirming the rule target's DLQ configuration.

### Step 2 — Inspect complete DLQ messages

```bash
jq '.Messages[]?' \
  evidence/fault-dlq-receive.json
```

### Step 3 — Extract diagnostic attributes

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

### Step 4 — Inspect error code

```bash
jq -r '
  .Messages[]?
  | .MessageAttributes.ERROR_CODE.StringValue
' evidence/fault-dlq-receive.json
```

A possible result:

```text
NO_PERMISSIONS
```

### Step 5 — Inspect error message

```bash
jq -r '
  .Messages[]?
  | .MessageAttributes.ERROR_MESSAGE.StringValue
' evidence/fault-dlq-receive.json
```

The error may indicate that EventBridge cannot perform `lambda:InvokeFunction` because the target function's resource policy does not authorize it.

### Step 6 — Correlate EventId

```bash
jq -e \
  --arg id "$FAULT_EVENT_ID" '
  [
    .Messages[]?
    | .Body
    | fromjson?
    | select(.id == $id)
  ]
  | length > 0
' evidence/fault-dlq-receive.json
```

Expected when the failed event reaches the DLQ:

```text
true
```

### Step 7 — Verify target ARN

```bash
jq -e \
  --arg arn "$FUNCTION_ARN" '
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

### Evidence Summary

| Evidence | Purpose |
|---|---|
| fault-publish.json | Event accepted |
| rule-during-fault.json | Rule enabled |
| targets-during-fault.json | Lambda target attached |
| lambda-policy-before-fault.json | Permission existed |
| lambda-policy-after-fault.json | Permission removed or missing |
| fault-lambda-logs.json | Handler execution observation |
| fault-dlq-receive.json | Delivery failure diagnostics |

### Important

Do not delete the failed event until its diagnostic information has been preserved.

---

## 23. Investigate the Root Cause

### Step 1 — Verify Lambda state

```bash
aws lambda get-function-configuration \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/lambda-during-fault.json
```

```bash
jq '{
  FunctionName,
  State,
  Runtime,
  Role,
  LastUpdateStatus
}' evidence/lambda-during-fault.json
```

Expected: `Active`.

### Step 2 — Inspect rule configuration

```bash
aws events describe-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/rule-investigation.json
```

### Step 3 — Inspect target configuration

```bash
aws events list-targets-by-rule \
  --rule "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION" \
  > evidence/target-investigation.json
```

### Step 4 — Verify target ARN

```bash
jq -e \
  --arg arn "$FUNCTION_ARN" '
  [
    .Targets[]
    | select(.Arn == $arn)
  ]
  | length == 1
' evidence/target-investigation.json
```

Expected:

```text
true
```

### Step 5 — Check current Lambda policy

```bash
aws lambda get-policy \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION"
```

If the policy has no statements, the API can return `ResourceNotFoundException`.

### Step 6 — Inspect baseline permission

```bash
jq -r '.Policy' \
  evidence/lambda-policy-before-fault.json |
jq .
```

Verify the original permission contained:

```text
Sid = AllowEventBridgeLab05
Principal = events.amazonaws.com
Action = lambda:InvokeFunction
SourceArn = Lab 05 Rule ARN
```

### Step 7 — Create a complete test event

```bash
jq -n \
  --arg account "$ACCOUNT_ID" \
  --arg region "$AWS_REGION" \
  '{
    version: "0",
    id: "11111111-2222-3333-4444-555555555555",
    source: "com.lab05.security",
    "detail-type": "SecurityFinding",
    account: $account,
    time: "2026-12-04T15:00:00Z",
    region: $region,
    resources: [],
    detail: {
      finding_id: "FIND-5002",
      severity: "HIGH",
      phase: "FAULT"
    }
  }' > test-event.json
```

### Step 8 — Verify event pattern matching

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

### Investigation Summary

| Component | Finding |
|---|---|
| Event bus | Healthy |
| Rule | ENABLED |
| Event pattern | Matches |
| Target ARN | Correct |
| Lambda | Active |
| Lambda execution role | Correct |
| Lambda resource-based policy | Missing EventBridge statement |
| Expected authorization error | NO_PERMISSIONS |
| Root cause | Missing invoke permission |

---

## 24. CloudWatch Metrics Investigation

CloudWatch provides EventBridge rule and target-delivery metrics.

For classic custom event buses, the relevant EventBridge rule metrics use the `AWS/Events` namespace and both `EventBusName` and `RuleName` dimensions. Newer custom event bus observability may also expose `AWS/EventsV2` metrics.

### Relevant Metrics

| Metric | Purpose |
|---|---|
| TriggeredRules | Rule trigger activity |
| Invocations | Target invocation activity |
| FailedInvocations | Failed target invocations |
| InvocationsSentToDlq | Failed events delivered to the DLQ |
| InvocationsFailedToBeSentToDlq | Failures sending events to the DLQ |

### Step 1 — Configure monitoring window

```bash
export START_TIME=$(date -u -d '60 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 2 — Query triggered rules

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

### Step 3 — Query invocations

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

### Step 4 — Query failed invocations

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

### Step 5 — Query DLQ delivery metrics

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

### Step 6 — Query failed DLQ deliveries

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

### Step 7 — Inspect results

```bash
jq . evidence/triggered-rules.json
jq . evidence/invocations.json
jq . evidence/failed-invocations.json
jq . evidence/invocations-sent-to-dlq.json
jq . evidence/invocations-failed-to-dlq.json
```

### Interpretation

Expected behavior for the fault:

- The rule continues matching valid events.
- Lambda invocation fails because permission is missing.
- Failed invocation metrics may increase.
- The diagnostic DLQ may receive the rejected event.
- No corresponding Lambda application log should appear after the unauthorized invocation is rejected.

CloudWatch metrics can be delayed. Compare their timestamps with `fault-start.txt`.

---

## 25. Root Cause Analysis — Five Whys

### Primary Root Cause

The Lambda resource-based policy no longer contains the statement authorizing the EventBridge rule to invoke the function.

### Five Whys

**Why 1 — Why wasn't FIND-5002 processed?**

EventBridge could not successfully invoke Lambda.

**Why 2 — Why did invocation fail?**

Lambda's resource-based policy did not authorize the EventBridge service principal.

**Why 3 — Why was authorization missing?**

The `AllowEventBridgeLab05` statement was deliberately removed.

**Why 4 — Why didn't the Lambda execution role allow invocation?**

The execution role controls AWS permissions available to Lambda after execution starts, not whether EventBridge may invoke it.

**Why 5 — How could the incident be prevented?**

Manage Lambda permissions through reviewed infrastructure as code, monitor invocation failures, and verify end-to-end event processing following policy changes.

### Root Cause Diagram

```text
Lambda Resource Policy Modified
            |
            v
EventBridge Permission Removed
            |
            v
Security Finding Published
            |
            v
EventBridge Rule Matches
            |
            v
Lambda Invocation Requested
            |
            X
Authorization Denied
            |
            v
Lambda Does Not Execute
            |
            v
EventBridge Failure / DLQ
```

### Root Cause Classification

| Category | Finding |
|---|---|
| AWS integration | EventBridge to Lambda |
| Failure type | Resource-based authorization |
| Missing action | lambda:InvokeFunction |
| Required principal | events.amazonaws.com |
| Lambda execution role | Healthy |
| Event pattern | Correct |
| Target ARN | Correct |
| Root cause | Invocation permission removed |
| Remediation | Restore source-scoped Lambda permission |

---

## 26. Remediation — Restore Invocation Permission

### Step 1 — Re-add permission

```bash
aws lambda add-permission \
  --function-name "$FUNCTION_NAME" \
  --statement-id "$STATEMENT_ID" \
  --action lambda:InvokeFunction \
  --principal events.amazonaws.com \
  --source-arn "$RULE_ARN" \
  --region "$AWS_REGION" \
  > evidence/lambda-permission-restored.json
```

### Step 2 — Retrieve repaired policy

```bash
aws lambda get-policy \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/lambda-policy-restored.json
```

### Step 3 — Validate permission

```bash
jq -r '.Policy' \
  evidence/lambda-policy-restored.json |
jq -e \
  --arg sid "$STATEMENT_ID" \
  --arg rule "$RULE_ARN" '
  [
    .Statement[]
    | select(
        .Sid == $sid
        and .Principal.Service == "events.amazonaws.com"
        and .Action == "lambda:InvokeFunction"
        and .Condition.ArnLike["AWS:SourceArn"] == $rule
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
Lambda Resource-Based Policy
       |
       v
events.amazonaws.com Authorized
       |
       v
lambda:InvokeFunction Allowed
```

Allow policy changes to propagate before testing recovery.

---

## 27. Recovery Verification — FIND-5003

### Step 1 — Create recovery event

```bash
jq -n \
  --arg bus "$BUS_NAME" \
  '[{
    Source: "com.lab05.security",
    DetailType: "SecurityFinding",
    Detail: ({
      finding_id: "FIND-5003",
      severity: "LOW",
      phase: "RECOVERY"
    } | tojson),
    EventBusName: $bus
  }]' > recovery-event.json
```

### Step 2 — Publish event

```bash
aws events put-events \
  --entries file://recovery-event.json \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 3 — Verify publication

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

### Step 4 — Query Lambda logs

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --filter-pattern '"FIND-5003"' \
  --region "$AWS_REGION" \
  > evidence/recovery-lambda-logs.json
```

### Step 5 — Verify Lambda processed the event

```bash
jq -e '
  [
    .events[]?
    | select(.message | contains("FIND-5003"))
  ]
  | length > 0
' evidence/recovery-lambda-logs.json
```

Expected:

```text
true
```

Repeat the log query if necessary to account for invocation and log ingestion delays.

### Step 6 — Inspect application result

```bash
jq -r '.events[]?.message' \
  evidence/recovery-lambda-logs.json
```

### Recovery Comparison

| Check | Baseline | Fault | Recovery |
|---|---|---|---|
| Event bus | Healthy | Healthy | Healthy |
| Rule | ENABLED | ENABLED | ENABLED |
| Event pattern | Correct | Correct | Correct |
| Lambda function | Active | Active | Active |
| Lambda execution role | Healthy | Healthy | Healthy |
| Invoke permission | Present | Missing | Restored |
| Event | FIND-5001 | FIND-5002 | FIND-5003 |
| Lambda execution | Verified | Not observed | Verified |
| DLQ error | None expected | Authorization failure | No new failure expected |

### Important Recovery Consideration

Restoring Lambda permission does not automatically replay FIND-5002 after it has reached the EventBridge DLQ.

Recover the event separately if business or security requirements demand it.

---

## 28. Security, Cost, Monitoring, and Cleanup

### Cloud Security Engineering Considerations

**Least privilege:** Scope `lambda:InvokeFunction` permission to the exact EventBridge rule.

**Execution-role separation:** Do not confuse the Lambda execution role with its resource-based invocation policy.

**Auditability:** Review `AddPermission` and `RemovePermission` activity in CloudTrail.

**Detection reliability:** Monitor failed invocations so critical security findings do not silently stop reaching processors.

**DLQ protection:** Preserve diagnostic records until failed events have been investigated and recovered when necessary.

**Sensitive information:** Avoid including secrets or unnecessary personal data in event payloads or logs.

**Infrastructure as code:** Use Terraform or CloudFormation to prevent accidental permission drift.

**Idempotency:** Make finding processing safe for duplicate or recovered events.

### Cost Management

Potential costs come from:

- Custom EventBridge event ingestion.
- Lambda invocations and compute duration.
- SQS API requests.
- CloudWatch Logs and monitoring.

Use small fabricated events and remove unused resources after the lab.

### Save Lab Variables

```bash
cat > lab05-resources.env <<EOF
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export ACCOUNT_ID="$ACCOUNT_ID"
export BUS_NAME="$BUS_NAME"
export BUS_ARN="$BUS_ARN"
export RULE_NAME="$RULE_NAME"
export RULE_ARN="$RULE_ARN"
export FUNCTION_NAME="$FUNCTION_NAME"
export FUNCTION_ARN="$FUNCTION_ARN"
export ROLE_NAME="$ROLE_NAME"
export ROLE_ARN="$ROLE_ARN"
export DLQ_NAME="$DLQ_NAME"
export DLQ_ARN="$DLQ_ARN"
export DLQ_URL="$DLQ_URL"
export TARGET_ID="$TARGET_ID"
export STATEMENT_ID="$STATEMENT_ID"
export LOG_GROUP="$LOG_GROUP"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab05-resources.env
```

Restore later:

```bash
source lab05-resources.env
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

The receipt handle can be extracted using:

```bash
export DLQ_RECEIPT=$(jq -r \
  --arg id "$FAULT_EVENT_ID" '
  .Messages[]?
  | select((.Body | fromjson? | .id) == $id)
  | .ReceiptHandle
' evidence/dlq-final-receive.json)
```

Delete only after preserving or handling the failed event:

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

aws lambda list-tags \
  --resource "$FUNCTION_ARN" \
  --region "$AWS_REGION"

aws iam list-role-tags \
  --role-name "$ROLE_NAME"

aws sqs list-queue-tags \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

Confirm the `Project` tag is `EventBridge-Troubleshooting-Lab05`.

### Cleanup Step 2 — Remove EventBridge Target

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

### Cleanup Step 3 — Delete EventBridge Rule

```bash
aws events delete-rule \
  --name "$RULE_NAME" \
  --event-bus-name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Cleanup Step 4 — Delete Event Bus

```bash
aws events delete-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"
```

### Cleanup Step 5 — Delete Lambda

```bash
aws lambda delete-function \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION"
```

### Cleanup Step 6 — Detach IAM Policy

```bash
aws iam detach-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-arn \
    arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
```

### Cleanup Step 7 — Delete IAM Role

```bash
aws iam delete-role \
  --role-name "$ROLE_NAME"
```

### Cleanup Step 8 — Delete Diagnostic DLQ

```bash
aws sqs delete-queue \
  --queue-url "$DLQ_URL" \
  --region "$AWS_REGION"
```

### Cleanup Step 9 — Optional CloudWatch Log Group Removal

Verify that the log group belongs to this lab:

```bash
aws logs describe-log-groups \
  --log-group-name-prefix "$LOG_GROUP" \
  --region "$AWS_REGION"
```

After verifying the exact log group and preserving required evidence:

```bash
aws logs delete-log-group \
  --log-group-name "$LOG_GROUP" \
  --region "$AWS_REGION"
```

### Cleanup Step 10 — Verify Deletion

```bash
aws events describe-event-bus \
  --name "$BUS_NAME" \
  --region "$AWS_REGION"

aws lambda get-function \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION"

aws iam get-role \
  --role-name "$ROLE_NAME"

aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --region "$AWS_REGION"
```

Expected: resource-not-found responses after cleanup completes.

### Cleanup Summary

| Resource | Expected State |
|---|---|
| EventBridge bus | Deleted |
| EventBridge rule | Deleted |
| Lambda target | Removed |
| Lambda function | Deleted |
| Lambda resource policy | Removed with function |
| IAM role | Deleted |
| Diagnostic DLQ | Deleted |
| CloudWatch log group | Optionally deleted |
| Private evidence | Retained locally |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-EB-005 |
| Primary service | EventBridge |
| Target service | AWS Lambda |
| Failure type | Authorization |
| Root cause | Missing resource-based invocation permission |
| Required action | lambda:InvokeFunction |
| Required principal | events.amazonaws.com |
| Baseline finding | FIND-5001 |
| Fault finding | FIND-5002 |
| Recovery finding | FIND-5003 |
| Expected error | NO_PERMISSIONS |
| Remediation | Lambda AddPermission |
| Verification | CloudWatch application logs |
| Incident status | Resolved after successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured WSL2 and AWS CLI |
| Event bus | Created custom bus |
| Lambda | Created security processor |
| IAM | Created execution role |
| EventBridge rule | Configured matching pattern |
| DLQ | Created and authorized SQS |
| Permission | Granted EventBridge invocation |
| Baseline | Processed FIND-5001 |
| Fault injection | Removed Lambda invocation permission |
| Incident | FIND-5002 not processed |
| Investigation | Examined Lambda policy and DLQ |
| Monitoring | Reviewed CloudWatch metrics |
| Root cause | Missing InvokeFunction authorization |
| Remediation | Restored Lambda permission |
| Recovery | Processed FIND-5003 |
| Cleanup | Removed lab resources |

This is a simulated incident workflow, not a record of measured production timestamps.

### Interview Questions and Answers

**Q1. What is the purpose of a Lambda resource-based policy?**

It controls which principals can invoke or access the Lambda function.

**Q2. What is the difference between a Lambda execution role and its resource-based policy?**

The execution role controls what Lambda can do after execution begins. The resource-based policy controls who may invoke it.

**Q3. What principal does EventBridge use?**

`events.amazonaws.com`.

**Q4. Which permission does EventBridge need to invoke Lambda?**

`lambda:InvokeFunction`.

**Q5. Why is SourceArn important?**

It restricts the permission to the intended EventBridge rule.

**Q6. Why might PutEvents succeed but Lambda not run?**

EventBridge publication and target invocation are separate operations.

**Q7. How do you inspect Lambda resource-based permissions?**

Use `aws lambda get-policy`.

**Q8. How do you add EventBridge invocation permission?**

Use `aws lambda add-permission` with the required principal, action, and rule ARN.

**Q9. How do you remove a Lambda policy statement?**

Use `aws lambda remove-permission` with the statement ID.

**Q10. Why might GetPolicy return ResourceNotFoundException?**

The function may have no resource-based policy.

**Q11. Why aren't Lambda application logs necessarily created for denied invocation attempts?**

Because Lambda might never start executing.

**Q12. What is an EventBridge target DLQ?**

An SQS queue that can preserve eligible events EventBridge failed to deliver.

**Q13. What does NO_PERMISSIONS mean?**

It indicates a target authorization problem.

**Q14. How can you verify event matching separately?**

Use `TestEventPattern`.

**Q15. What is FailedInvocations?**

An EventBridge metric reporting failed target invocations.

**Q16. Does restoring permission automatically replay DLQ messages?**

No.

**Q17. How can you prevent permission drift?**

Use infrastructure as code, deployment reviews, and automated integration tests.

**Q18. What security risk does this incident demonstrate?**

Security events may fail to reach detection or automation systems when invocation authorization is removed.

**Q19. Does a healthy Lambda execution role prove EventBridge can invoke it?**

No. The invocation permission must be checked separately.

**Q20. How would you explain this lab in an interview?**

I deployed a custom Amazon EventBridge bus, an enabled rule, and a Python Lambda function for processing security findings. I configured the Lambda execution role and granted EventBridge permission through Lambda's resource-based policy. After verifying successful delivery of a baseline event, I deliberately removed the EventBridge invocation permission. The rule continued matching events, but Lambda no longer executed for the fault event. I investigated the Lambda policy, EventBridge configuration, CloudWatch metrics, and DLQ error details. I identified the missing `lambda:InvokeFunction` permission as the root cause, restored it with the correct EventBridge rule ARN, and verified recovery through Lambda application logs.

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
│   ├── README.md
│   ├── .gitignore
│   ├── lambda-trust-policy.json
│   ├── lambda_function.py
│   ├── lambda-function.zip
│   ├── event-pattern.json
│   ├── target.json
│   ├── test-event.json
│   ├── baseline-event.json
│   ├── fault-event.json
│   ├── recovery-event.json
│   ├── dlq-policy.json
│   ├── dlq-attributes.json
│   ├── lab05-resources.env
│   │
│   └── evidence/
│       ├── bus-created.json
│       ├── bus-baseline.json
│       ├── role-created.json
│       ├── role-baseline.json
│       ├── lambda-created.json
│       ├── lambda-baseline.json
│       ├── rule-created.json
│       ├── rule-baseline.json
│       ├── dlq-created.json
│       ├── dlq-baseline.json
│       ├── lambda-permission-created.json
│       ├── lambda-policy-baseline.json
│       ├── targets-created.json
│       ├── targets-baseline.json
│       ├── baseline-publish.json
│       ├── baseline-lambda-logs.json
│       ├── lambda-policy-before-fault.json
│       ├── lambda-policy-after-fault.json
│       ├── targets-during-fault.json
│       ├── rule-during-fault.json
│       ├── fault-start.txt
│       ├── fault-publish.json
│       ├── fault-lambda-logs.json
│       ├── fault-dlq-receive.json
│       ├── lambda-during-fault.json
│       ├── rule-investigation.json
│       ├── target-investigation.json
│       ├── pattern-test.json
│       ├── triggered-rules.json
│       ├── invocations.json
│       ├── failed-invocations.json
│       ├── invocations-sent-to-dlq.json
│       ├── invocations-failed-to-dlq.json
│       ├── lambda-permission-restored.json
│       ├── lambda-policy-restored.json
│       ├── recovery-publish.json
│       ├── recovery-lambda-logs.json
│       ├── dlq-final-receive.json
│       └── targets-removed.json
│
├── 06-eventbridge-to-sqs-failure/
├── 07-dead-letter-queue-configuration/
├── 08-event-archive-and-replay-troubleshooting/
├── 09-eventbridge-cross-account-event-failure/
└── 10-eventbridge-pipes-processing-failure/
```

### Recommended Public GitHub Structure

```text
05-eventbridge-to-lambda-permission-error/
├── README.md
├── .gitignore
├── lambda-trust-policy.json
├── lambda_function.py
├── event-pattern.json
├── test-event.json
├── baseline-event.json
├── fault-event.json
└── recovery-event.json
```

Generated account-specific policy files, deployment archives, environment variables, and private evidence are excluded from Git.

The README contains the complete commands needed to recreate the environment.

### Recommended `.gitignore`

```gitignore
evidence/
*.zip

dlq-policy.json
dlq-attributes.json
target.json
lab05-resources.env

.env
.env.*
*.pem
*.key
*.log

__pycache__/
*.pyc
```

### Skills Demonstrated

- Amazon EventBridge.
- Custom event buses.
- EventBridge rules and targets.
- Event pattern validation.
- AWS Lambda deployment.
- Python Lambda development.
- IAM execution roles.
- Lambda resource-based policies.
- `lambda:InvokeFunction`.
- `events.amazonaws.com`.
- `lambda.amazonaws.com`.
- EventBridge target DLQs.
- SQS resource-based policies.
- CloudWatch Logs.
- EventBridge invocation metrics.
- AWS CLI v2.
- WSL2 Ubuntu.
- Bash and jq.
- Controlled fault injection.
- Root cause investigation.
- Least-privilege remediation.
- Cloud Security Engineering.
- Production-style incident response.

### Lessons Learned

This lab demonstrates how an EventBridge rule can successfully match a security event but fail to invoke its Lambda target.

We created a custom event bus, an EventBridge rule, a Python Lambda function, and a diagnostic DLQ.

We established a healthy baseline by publishing FIND-5001 and verifying its Lambda log entry.

Next, we removed the Lambda resource-based permission authorizing EventBridge invocation.

The event bus continued accepting events and the rule continued matching.

However, Lambda did not process FIND-5002 because the invocation request was unauthorized.

We investigated the rule, target, Lambda policy, DLQ error metadata, and CloudWatch metrics.

We restored the source-scoped Lambda invocation permission and verified that FIND-5003 was processed successfully.

Finally, we reviewed prevention strategies, monitoring, security controls, cost management, and cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-EB-005 |
| Scenario | EventBridge to Lambda Permission Error |
| Event Bus | eb-lab05-security-bus |
| Rule | eb-lab05-security-rule |
| Lambda | eb-lab05-security-processor |
| DLQ | eb-lab05-eventbridge-dlq |
| Baseline | FIND-5001 processed |
| Fault injection | Removed Lambda permission |
| Fault event | FIND-5002 |
| Fault observation | Lambda execution not observed |
| Expected error | NO_PERMISSIONS |
| Root cause | Missing lambda:InvokeFunction |
| Remediation | Restore Lambda resource-based permission |
| Recovery | FIND-5003 processed |
| Verification | CloudWatch Logs |
| Security | Reviewed |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful recovery verification |

### Final Conclusion

Amazon EventBridge requires appropriate target authorization even when an event bus, rule, event pattern, and Lambda function are correctly configured.

A healthy Lambda execution role does not independently authorize EventBridge invocation.

Cloud Engineers and Cloud Security Engineers must understand Lambda resource-based policies, EventBridge service principals, `SourceArn` restrictions, CloudWatch monitoring, and diagnostic DLQs.

**Key Takeaway:** When EventBridge matches events but Lambda never executes, inspect the Lambda resource-based policy and verify that the intended EventBridge rule has `lambda:InvokeFunction` permission.

---

## Official AWS Documentation

- [Amazon EventBridge User Guide](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-what-is.html)
- [EventBridge Target Configuration](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-targets.html)
- [Troubleshooting EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-troubleshooting.html)
- [EventBridge Dead-Letter Queues](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-rule-dlq.html)
- [Monitoring EventBridge with CloudWatch](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-monitoring.html)
- [Lambda Resource-Based Policies](https://docs.aws.amazon.com/lambda/latest/dg/access-control-resource-based.html)
- [AWS CLI — Lambda AddPermission](https://docs.aws.amazon.com/cli/latest/reference/lambda/add-permission.html)
- [AWS CLI — Lambda RemovePermission](https://docs.aws.amazon.com/cli/latest/reference/lambda/remove-permission.html)
- [AWS CLI — Lambda GetPolicy](https://docs.aws.amazon.com/cli/latest/reference/lambda/get-policy.html)
- [AWS CLI — EventBridge PutTargets](https://docs.aws.amazon.com/cli/latest/reference/events/put-targets.html)
- [AWS CLI — EventBridge PutEvents](https://docs.aws.amazon.com/cli/latest/reference/events/put-events.html)
- [EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)
- [Lambda Pricing](https://aws.amazon.com/lambda/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)