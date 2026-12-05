# Lab 09 — Amazon EventBridge Cross-Account Event Failure

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to investigate and resolve a cross-account Amazon EventBridge integration failure caused by a missing destination event-bus resource-based permission.

Amazon EventBridge allows applications in different AWS accounts to exchange events through event buses.

This architecture is commonly used in multi-account AWS environments for centralized security monitoring, business event processing, audit automation, and service integration.

However, cross-account delivery requires permissions in both AWS accounts.

The source account must authorize EventBridge to send events to the destination event bus, and the destination account must authorize the incoming cross-account event.

Common causes of cross-account EventBridge failures include:

- Missing destination event-bus permissions.
- Incorrect `events:PutEvents` authorization.
- Missing forwarding IAM execution roles.
- Incorrect IAM trust policies.
- Incorrect source or destination ARNs.
- Disabled EventBridge rules.
- Incorrect event patterns.
- Missing destination target permissions.
- AWS Organizations service control policy restrictions.
- Cross-Region configuration errors.
- Missing diagnostic dead-letter queues.

In this lab, we use **two separate AWS accounts**.

Account A acts as the source account, while Account B acts as the destination account.

We configure a source EventBridge bus and forwarding rule, an IAM execution role, a destination event bus with a resource policy, a receiving rule, an SQS queue, and a diagnostic dead-letter queue.

First, we publish a test event and verify successful cross-account delivery.

Next, we deliberately remove the destination event-bus permission authorizing Account A.

The source EventBridge rule continues matching events, and its IAM role retains permission to call `events:PutEvents`, but the destination bus no longer authorizes the sender.

We investigate the failure using AWS CLI, resource-based policies, IAM roles, CloudWatch metrics, and diagnostic DLQ records.

Finally, we restore the missing permission, verify delivery recovery, and safely delete the resources in both accounts.

**Primary Learning Outcome:** Understand both sides of cross-account EventBridge authorization and troubleshoot event-delivery failures using production-style evidence.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-EB-009 |
| Lab | EventBridge Cross-Account Event Failure |
| Difficulty | Advanced |
| Primary Service | Amazon EventBridge |
| Supporting Services | AWS IAM, Amazon SQS, CloudWatch |
| AWS Accounts | Two separate accounts |
| Account A | Source |
| Account B | Destination |
| Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| Source Profile | `source` |
| Destination Profile | `destination` |
| Source Event Bus | `eb-lab09-source-bus` |
| Source Rule | `eb-lab09-forward-rule` |
| Destination Event Bus | `eb-lab09-destination-bus` |
| Destination Rule | `eb-lab09-receive-rule` |
| Destination Queue | `eb-lab09-received-events` |
| Source Diagnostic DLQ | `eb-lab09-forward-dlq` |
| Forwarding IAM Role | `eb-lab09-forward-role` |
| Inline Role Policy | `eb-lab09-forward-policy` |
| Bus Permission Statement | `AllowSourceAccountLab09` |
| Event Source | `com.lab09.orders` |
| Detail Type | `OrderCreated` |
| Baseline Event | ORD-9001 |
| Fault Event | ORD-9002 |
| Recovery Event | ORD-9003 |
| Fault Injection | Remove destination bus permission |
| Root Cause | Missing destination resource-based authorization |
| Remediation | Restore `events:PutEvents` permission |
| Project Tag | `EventBridge-Troubleshooting-Lab09` |

### Incident Classification

**Category:** Cross-Account Integration Failure

**Failure Type:** Resource-Based Authorization

**Affected Component:** Destination EventBridge Event Bus

**Potential Business Impact:** Events originating in one AWS account cannot reach applications in another account.

---

## 02. Learning Objectives

This lab covers:

1. AWS multi-account architecture.
2. Amazon EventBridge custom event buses.
3. Cross-account event forwarding.
4. Source and destination accounts.
5. AWS CLI named profiles.
6. AWS STS identity verification.
7. EventBridge event patterns.
8. EventBridge forwarding rules.
9. EventBridge receiving rules.
10. IAM execution roles.
11. IAM trust policies.
12. `events.amazonaws.com`.
13. `sts:AssumeRole`.
14. `events:PutEvents`.
15. IAM identity-based policies.
16. EventBridge resource-based policies.
17. `PutPermission`.
18. `RemovePermission`.
19. `PutTargets`.
20. Cross-account event-bus targets.
21. SQS destination queues.
22. SQS queue resource policies.
23. EventBridge target DLQs.
24. EventId correlation.
25. CloudWatch metrics.
26. AWS CLI troubleshooting.
27. Fault injection.
28. Root cause analysis.
29. Least-privilege remediation.
30. Multi-account cleanup.

---

## 03. Production Incident Scenario

### Business Context

A company separates its AWS workloads into multiple accounts for security, billing, and operational isolation.

The application account publishes order events.

A separate processing account receives those events and forwards them to an SQS queue.

### Expected Behavior

```text
Account A — Application
        |
        v
Source EventBridge Bus
        |
        v
Forwarding Rule
        |
        v
IAM Forwarding Role
        |
        v
Cross-Account PutEvents
        |
        v
Account B — Destination Event Bus
        |
        v
Receiving Rule
        |
        v
SQS Queue
        |
        v
Order Processing
```

### Incident Description

A security deployment removes the destination event bus's resource policy statement allowing Account A to publish events.

The source event bus and forwarding IAM role remain healthy.

However, Account B no longer authorizes cross-account ingestion.

### Observable Symptoms

- Source `PutEvents` succeeds.
- Source forwarding rule is enabled.
- Source IAM role still allows `events:PutEvents`.
- Source target points to the correct destination bus.
- Destination event bus exists.
- Destination permission statement is missing.
- Destination processing queue does not receive the fault event.
- EventBridge can report failed target invocation activity.
- The source diagnostic DLQ may contain the failed event and error metadata.

### Business Impact

- Interrupted multi-account workflows.
- Delayed order processing.
- Missing security events.
- Incomplete centralized monitoring.
- Delayed compliance automation.
- Increased operational investigation time.

---

## 04. Healthy Cross-Account Architecture

```text
              AWS ACCOUNT A — SOURCE
  +------------------------------------------+
  |                                          |
  |  Order Application                       |
  |         |                                |
  |         v                                |
  |  Source EventBridge Bus                  |
  |         |                                |
  |         v                                |
  |  Forwarding Rule                         |
  |         |                                |
  |         v                                |
  |  IAM Execution Role                      |
  |  events:PutEvents Allowed                |
  |         |                                |
  +---------|--------------------------------+
            |
            | Cross-Account Event Delivery
            v
  +------------------------------------------+
  |       AWS ACCOUNT B — DESTINATION        |
  |                                          |
  |  Destination Event-Bus Resource Policy   |
  |  Allows Account A                        |
  |         |                                |
  |         v                                |
  |  Destination EventBridge Bus             |
  |         |                                |
  |         v                                |
  |  Receiving Rule                          |
  |         |                                |
  |         v                                |
  |  SQS Queue                               |
  |         |                                |
  |         v                                |
  |  Order Event Received                    |
  +------------------------------------------+
```

### Component Responsibilities

| Component | Responsibility |
|---|---|
| Source Bus | Accept application events |
| Source Rule | Match and forward events |
| Forwarding IAM Role | Authorize destination PutEvents |
| Destination Bus Policy | Authorize incoming account |
| Destination Bus | Receive cross-account events |
| Destination Rule | Match received events |
| Destination SQS Queue | Store delivered events |
| Source DLQ | Preserve eligible forwarding failures |
| CloudWatch | Monitor invocation failures |
| AWS CLI Profiles | Separate operations by account |

---

## 05. Faulty Cross-Account Architecture

```text
Account A — Source
        |
        v
Source EventBridge Rule
        |
        v
IAM Forwarding Role
events:PutEvents Allowed
        |
        v
Account B — Destination
        |
        v
Event Bus Resource Policy
        |
        X
Source Account Not Authorized
        |
        v
Cross-Account Delivery Failure
        |
        v
Source Target DLQ
        |
        v
Failure Diagnostics
```

### Failure Isolation

| Layer | State |
|---|---|
| Account A event bus | Healthy |
| Account A forwarding rule | ENABLED |
| Account A IAM role | Correct |
| Destination event bus ARN | Correct |
| Account B event bus | Exists |
| Account B resource policy | Missing permission |
| Destination receiving rule | ENABLED |
| Destination SQS queue | Available |
| Cross-account delivery | Denied |

---

## 06. Cross-Account EventBridge Authorization

Cross-account delivery involves separate authorization decisions.

### Source Account Authorization

The source forwarding role requires an identity-based policy permitting:

```text
Action = events:PutEvents

Resource = Destination Event Bus ARN
```

### Destination Account Authorization

The destination event bus must permit the sender:

```text
Principal = Account A

Action = events:PutEvents

Resource = Destination Event Bus ARN
```

### Trust Policy

The forwarding IAM role must trust the EventBridge service principal:

```text
events.amazonaws.com
```

### Authorization Flow

```text
EventBridge Source Rule
        |
        v
Assume Forwarding IAM Role
        |
        v
Check Identity Policy
        |
        v
Check Destination Bus Policy
        |
        v
Cross-Account Event Accepted
```

### Important

A working source IAM role cannot replace a missing destination event-bus resource-based permission.

Similarly, a destination permission cannot compensate for missing authorization on the source forwarding role.

---

## 07. IAM Identity Policies vs. Resource-Based Policies

| Feature | Source IAM Policy | Destination Bus Policy |
|---|---|---|
| Location | Account A | Account B |
| Attached To | IAM execution role | EventBridge event bus |
| Purpose | Permit forwarding | Permit cross-account ingestion |
| Main Action | events:PutEvents | events:PutEvents |
| Resource | Destination bus ARN | Destination bus ARN |
| Principal | Implicit role identity | Source account or principal |
| Fault in this lab | None | Permission removed |

### Security Lesson

AWS cross-account access depends on the applicable permissions and organizational controls across both accounts.

A resource policy granting access to Account A does not automatically grant every identity in that account unrestricted access.

---

## 08. Cross-Account Forwarding Role

New cross-account EventBridge event-bus targets require an IAM execution role.

### Role Trust

```text
Principal: events.amazonaws.com

Action: sts:AssumeRole
```

### Role Permissions

```text
Action: events:PutEvents

Resource:
arn:aws:events:us-east-1:DEST_ACCOUNT_ID:event-bus/eb-lab09-destination-bus
```

### Least Privilege

Do not grant:

```text
events:*
```

across all resources when only `events:PutEvents` on one destination bus is needed.

### Production Recommendation

Manage the role using infrastructure as code and restrict trust to the applicable EventBridge source wherever supported.

---

## 09. Understanding the Source Diagnostic DLQ

An EventBridge target DLQ can preserve events that the forwarding rule cannot deliver successfully.

### Failure Handling

```text
Source Forwarding Rule
        |
        v
Cross-Account Bus Target
        |
     +--+--+
     |     |
  Success Failure
     |     |
     v     v
 Account B Retry / Failure Handling
           |
           v
        Source DLQ
           |
           v
    Error Diagnostics
```

### Diagnostic Attributes

An EventBridge DLQ message can include:

```text
ERROR_CODE
ERROR_MESSAGE
RULE_ARN
TARGET_ARN
RETRY_ATTEMPTS
EXHAUSTED_RETRY_CONDITION
```

A relevant cross-account error classification may be:

```text
CROSS_ACCOUNT_INGESTION_FAILED
```

Another possible result is a permissions-related error.

Always inspect the actual AWS response rather than assuming an exact error code.

### Important

The source DLQ is in Account A.

The successful event-processing queue is in Account B.

---

## 10. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Bash.
- jq.
- Access to two different AWS accounts.

### Account Requirements

The two AWS accounts must be different.

Both accounts must be owned or explicitly authorized for testing.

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
events:PutPermission
events:RemovePermission
events:ListTagsForResource

iam:CreateRole
iam:GetRole
iam:PutRolePolicy
iam:GetRolePolicy
iam:DeleteRolePolicy
iam:DeleteRole
iam:ListRoleTags
iam:PassRole

sqs:CreateQueue
sqs:GetQueueUrl
sqs:GetQueueAttributes
sqs:SetQueueAttributes
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:DeleteQueue
sqs:ListQueueTags

cloudwatch:GetMetricStatistics
cloudwatch:ListMetrics
```

These are relevant actions, not a complete IAM policy.

### Safety Rules

- Verify each AWS CLI profile before creating resources.
- Never perform the fault injection on production event buses.
- Use fabricated application events.
- Keep temporary AWS evidence private.
- Back up working resource policies.
- Verify both accounts before cleanup.
- Preserve required DLQ records.
- Do not modify unrelated IAM or event-bus resources.

---

## 11. Prepare WSL2 Ubuntu and AWS Profiles

### Step 1 — Create Repository Folder

```bash
cd ~/aws-eventbridge-troubleshooting-labs

mkdir -p 09-eventbridge-cross-account-event-failure

cd 09-eventbridge-cross-account-event-failure

mkdir -p evidence
```

### Step 2 — Verify Tools

```bash
aws --version

jq --version

aws configure list-profiles
```

### Step 3 — Configure Named Profiles

```bash
export SRC_PROFILE="source"
export DST_PROFILE="destination"
```

If the profiles do not already exist and your environment uses AWS IAM Identity Center:

```bash
aws configure sso --profile source
aws configure sso --profile destination
```

Authenticate:

```bash
aws sso login --profile "$SRC_PROFILE"

aws sso login --profile "$DST_PROFILE"
```

Use your existing authentication method instead if these profiles use IAM credentials or another supported mechanism.

### Step 4 — Verify Both Identities

```bash
aws sts get-caller-identity \
  --profile "$SRC_PROFILE"

aws sts get-caller-identity \
  --profile "$DST_PROFILE"
```

### Step 5 — Retrieve Account IDs

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

export SRC_ACCOUNT_ID=$(aws sts get-caller-identity \
  --profile "$SRC_PROFILE" \
  --query Account \
  --output text)

export DST_ACCOUNT_ID=$(aws sts get-caller-identity \
  --profile "$DST_PROFILE" \
  --query Account \
  --output text)
```

### Step 6 — Verify Different AWS Accounts

```bash
echo "Source Account: $SRC_ACCOUNT_ID"
echo "Destination Account: $DST_ACCOUNT_ID"

if [[ "$SRC_ACCOUNT_ID" == "$DST_ACCOUNT_ID" ]]; then
  echo "ERROR: Two different AWS accounts are required."
  exit 1
fi
```

**Do not continue if both profiles point to the same AWS account.**

---

## 12. Configure Lab Variables and Git Ignore

### Step 1 — Define Resource Names

```bash
export SRC_BUS="eb-lab09-source-bus"
export SRC_RULE="eb-lab09-forward-rule"

export DST_BUS="eb-lab09-destination-bus"
export DST_RULE="eb-lab09-receive-rule"

export DST_QUEUE="eb-lab09-received-events"
export DLQ_NAME="eb-lab09-forward-dlq"

export ROLE_NAME="eb-lab09-forward-role"
export ROLE_POLICY="eb-lab09-forward-policy"

export SRC_TARGET_ID="CrossAccountBusTarget"
export DST_TARGET_ID="DestinationQueueTarget"

export PERMISSION_SID="AllowSourceAccountLab09"

export PROJECT_TAG="EventBridge-Troubleshooting-Lab09"
```

### Step 2 — Define Resource ARNs

```bash
export SRC_BUS_ARN="arn:aws:events:${AWS_REGION}:${SRC_ACCOUNT_ID}:event-bus/${SRC_BUS}"

export SRC_RULE_ARN="arn:aws:events:${AWS_REGION}:${SRC_ACCOUNT_ID}:rule/${SRC_BUS}/${SRC_RULE}"

export DST_BUS_ARN="arn:aws:events:${AWS_REGION}:${DST_ACCOUNT_ID}:event-bus/${DST_BUS}"

export DST_RULE_ARN="arn:aws:events:${AWS_REGION}:${DST_ACCOUNT_ID}:rule/${DST_BUS}/${DST_RULE}"

export DST_QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${DST_ACCOUNT_ID}:${DST_QUEUE}"

export DLQ_ARN="arn:aws:sqs:${AWS_REGION}:${SRC_ACCOUNT_ID}:${DLQ_NAME}"

export ROLE_ARN="arn:aws:iam::${SRC_ACCOUNT_ID}:role/${ROLE_NAME}"
```

### Step 3 — Verify Variables

```bash
echo "$SRC_BUS_ARN"
echo "$SRC_RULE_ARN"
echo "$DST_BUS_ARN"
echo "$DST_RULE_ARN"
echo "$DST_QUEUE_ARN"
echo "$DLQ_ARN"
echo "$ROLE_ARN"
```

### Step 4 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Private incident evidence
evidence/

# Generated account-specific configuration
source-role-trust.json
source-role-policy.json
source-target.json
destination-target.json
destination-queue-policy.json
destination-queue-attributes.json
dlq-policy.json
dlq-attributes.json
lab09-resources.env

# Environment and credentials
.env
.env.*
*.pem
*.key
*.log
EOF
```

---

## 13. Verify Existing Resources

### Account A — Source Bus

```bash
aws events describe-event-bus \
  --name "$SRC_BUS" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION"
```

### Account A — Forwarding Role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME" \
  --profile "$SRC_PROFILE"
```

### Account B — Destination Bus

```bash
aws events describe-event-bus \
  --name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Account B — Destination Queue

```bash
aws sqs get-queue-url \
  --queue-name "$DST_QUEUE" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Expected Result

For a fresh exercise, the resources should not exist.

If any resource already exists, verify ownership before proceeding.

---

## 14. Create Both EventBridge Buses

### Step 1 — Source Event Bus in Account A

```bash
aws events create-event-bus \
  --name "$SRC_BUS" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-bus-created.json
```

### Step 2 — Verify Source Bus

```bash
aws events describe-event-bus \
  --name "$SRC_BUS" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-bus-baseline.json
```

```bash
jq -e \
  --arg arn "$SRC_BUS_ARN" \
  '.Arn == $arn' \
  evidence/source-bus-baseline.json
```

Expected:

```text
true
```

### Step 3 — Destination Event Bus in Account B

```bash
aws events create-event-bus \
  --name "$DST_BUS" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-bus-created.json
```

### Step 4 — Verify Destination Bus

```bash
aws events describe-event-bus \
  --name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-bus-baseline.json
```

```bash
jq -e \
  --arg arn "$DST_BUS_ARN" \
  '.Arn == $arn' \
  evidence/destination-bus-baseline.json
```

Expected:

```text
true
```

### Result

Two event buses exist in separate AWS accounts.

---

## 15. Create Destination SQS Queue and Policy

All commands in this section use Account B.

### Step 1 — Create Queue

```bash
aws sqs create-queue \
  --queue-name "$DST_QUEUE" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-queue-created.json
```

### Step 2 — Retrieve Queue URL

```bash
export DST_QUEUE_URL=$(aws sqs get-queue-url \
  --queue-name "$DST_QUEUE" \
  --query QueueUrl \
  --output text \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION")
```

### Step 3 — Generate SQS Resource Policy

```bash
jq -n \
  --arg queue "$DST_QUEUE_ARN" \
  --arg rule "$DST_RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowDestinationEventBridgeRule",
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
  }' > destination-queue-policy.json
```

### Step 4 — Generate Attributes

```bash
jq -n \
  --arg policy "$(jq -c . destination-queue-policy.json)" \
  '{Policy:$policy}' \
  > destination-queue-attributes.json
```

### Step 5 — Apply Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$DST_QUEUE_URL" \
  --attributes file://destination-queue-attributes.json \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Step 6 — Retrieve Queue Evidence

```bash
aws sqs get-queue-attributes \
  --queue-url "$DST_QUEUE_URL" \
  --attribute-names QueueArn Policy \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-queue-baseline.json
```

### Step 7 — Verify Queue ARN

```bash
jq -e \
  --arg arn "$DST_QUEUE_ARN" \
  '.Attributes.QueueArn == $arn' \
  evidence/destination-queue-baseline.json
```

Expected:

```text
true
```

### Step 8 — Verify SQS Authorization

```bash
jq -r '.Attributes.Policy' \
  evidence/destination-queue-baseline.json |
jq -e \
  --arg queue "$DST_QUEUE_ARN" \
  --arg rule "$DST_RULE_ARN" '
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

---

## 16. Create Destination Receiving Rule

All commands in this section use Account B.

### Step 1 — Create `destination-pattern.json`

```bash
cat > destination-pattern.json <<'EOF'
{
  "source": ["com.lab09.orders"],
  "detail-type": ["OrderCreated"]
}
EOF
```

### Step 2 — Create Rule

```bash
aws events put-rule \
  --name "$DST_RULE" \
  --event-bus-name "$DST_BUS" \
  --event-pattern file://destination-pattern.json \
  --state ENABLED \
  --description "Lab 09 cross-account receiving rule" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-rule-created.json
```

### Step 3 — Generate SQS Target

```bash
jq -n \
  --arg id "$DST_TARGET_ID" \
  --arg queue "$DST_QUEUE_ARN" \
  '[{
    Id: $id,
    Arn: $queue
  }]' > destination-target.json
```

### Step 4 — Attach Target

```bash
aws events put-targets \
  --rule "$DST_RULE" \
  --event-bus-name "$DST_BUS" \
  --targets file://destination-target.json \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-target-created.json
```

### Step 5 — Verify Registration

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/destination-target-created.json
```

Expected:

```text
true
```

### Step 6 — Verify Rule

```bash
aws events describe-rule \
  --name "$DST_RULE" \
  --event-bus-name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-rule-baseline.json
```

```bash
jq -e '.State == "ENABLED"' \
  evidence/destination-rule-baseline.json
```

Expected:

```text
true
```

---

## 17. Grant Destination Event-Bus Permission

Account B must authorize Account A to send events.

### Step 1 — Add Cross-Account Permission

```bash
aws events put-permission \
  --event-bus-name "$DST_BUS" \
  --action events:PutEvents \
  --principal "$SRC_ACCOUNT_ID" \
  --statement-id "$PERMISSION_SID" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Step 2 — Retrieve Destination Policy

```bash
aws events describe-event-bus \
  --name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-bus-authorized.json
```

### Step 3 — Inspect Policy

```bash
jq -r '.Policy' \
  evidence/destination-bus-authorized.json | jq .
```

### Step 4 — Verify Account A Permission

```bash
jq -r '.Policy' \
  evidence/destination-bus-authorized.json |
jq -e \
  --arg sid "$PERMISSION_SID" \
  --arg src "$SRC_ACCOUNT_ID" \
  --arg bus "$DST_BUS_ARN" '
  [
    .Statement[]
    | select(
        .Sid == $sid
        and .Effect == "Allow"
        and .Action == "events:PutEvents"
        and .Resource == $bus
        and (
          .Principal.AWS == ("arn:aws:iam::" + $src + ":root")
          or .Principal.AWS == $src
        )
      )
  ]
  | length == 1
'
```

Expected:

```text
true
```

The exact policy representation should be inspected rather than assumed. The grant permits Account A subject to other applicable authorization controls.

### Result

The destination bus now authorizes cross-account event publication from Account A.

---

## 18. Create Source Forwarding Rule and IAM Role

All AWS operations in this section use Account A.

### Step 1 — Create `source-pattern.json`

```bash
cat > source-pattern.json <<'EOF'
{
  "source": ["com.lab09.orders"],
  "detail-type": ["OrderCreated"]
}
EOF
```

### Step 2 — Create Forwarding Rule

```bash
aws events put-rule \
  --name "$SRC_RULE" \
  --event-bus-name "$SRC_BUS" \
  --event-pattern file://source-pattern.json \
  --state ENABLED \
  --description "Lab 09 cross-account forwarding rule" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-rule-created.json
```

### Step 3 — Verify Rule

```bash
aws events describe-rule \
  --name "$SRC_RULE" \
  --event-bus-name "$SRC_BUS" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-rule-baseline.json
```

```bash
jq -e '.State == "ENABLED"' \
  evidence/source-rule-baseline.json
```

Expected:

```text
true
```

### Step 4 — Generate IAM Trust Policy

```bash
jq -n \
  --arg rule "$SRC_RULE_ARN" \
  --arg account "$SRC_ACCOUNT_ID" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Effect: "Allow",
        Principal: {
          Service: "events.amazonaws.com"
        },
        Action: "sts:AssumeRole",
        Condition: {
          StringEquals: {
            "aws:SourceAccount": $account
          },
          ArnEquals: {
            "aws:SourceArn": $rule
          }
        }
      }
    ]
  }' > source-role-trust.json
```

### Step 5 — Create Forwarding Role

```bash
aws iam create-role \
  --role-name "$ROLE_NAME" \
  --assume-role-policy-document file://source-role-trust.json \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --profile "$SRC_PROFILE" \
  > evidence/source-role-created.json
```

### Step 6 — Generate Least-Privilege Policy

```bash
jq -n \
  --arg bus "$DST_BUS_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowForwardToDestinationEventBus",
        Effect: "Allow",
        Action: "events:PutEvents",
        Resource: $bus
      }
    ]
  }' > source-role-policy.json
```

### Step 7 — Attach Inline Policy

```bash
aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$ROLE_POLICY" \
  --policy-document file://source-role-policy.json \
  --profile "$SRC_PROFILE"
```

### Step 8 — Verify Role Permissions

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$ROLE_POLICY" \
  --profile "$SRC_PROFILE" \
  > evidence/source-role-policy-baseline.json
```

```bash
jq -e \
  --arg bus "$DST_BUS_ARN" '
  [
    .PolicyDocument.Statement[]
    | select(
        .Effect == "Allow"
        and .Action == "events:PutEvents"
        and .Resource == $bus
      )
  ]
  | length == 1
' evidence/source-role-policy-baseline.json
```

Expected:

```text
true
```

### Note on IAM Propagation

After creating or changing an IAM role, AWS may require time for permissions to become consistent.

Verify the role's trust and identity policies if EventBridge cannot assume it during initial setup.

---

## 19. Create Source Diagnostic DLQ

All AWS operations in this section use Account A.

### Step 1 — Create DLQ

```bash
aws sqs create-queue \
  --queue-name "$DLQ_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-dlq-created.json
```

### Step 2 — Retrieve Queue URL

```bash
export DLQ_URL=$(aws sqs get-queue-url \
  --queue-name "$DLQ_NAME" \
  --query QueueUrl \
  --output text \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION")
```

### Step 3 — Create DLQ Policy

```bash
jq -n \
  --arg queue "$DLQ_ARN" \
  --arg rule "$SRC_RULE_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowSourceRuleDLQ",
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
  }' > dlq-policy.json
```

### Step 4 — Generate Attributes

```bash
jq -n \
  --arg policy "$(jq -c . dlq-policy.json)" \
  '{Policy:$policy}' \
  > dlq-attributes.json
```

### Step 5 — Apply Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attributes file://dlq-attributes.json \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION"
```

### Step 6 — Verify DLQ

```bash
aws sqs get-queue-attributes \
  --queue-url "$DLQ_URL" \
  --attribute-names QueueArn Policy \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-dlq-baseline.json
```

```bash
jq -e \
  --arg arn "$DLQ_ARN" \
  '.Attributes.QueueArn == $arn' \
  evidence/source-dlq-baseline.json
```

Expected:

```text
true
```

### Important

The source DLQ captures eligible failures of Account A's forwarding target.

It is different from the successful destination SQS queue in Account B.

---

## 20. Attach the Cross-Account Target

### Step 1 — Generate Source Target

```bash
jq -n \
  --arg id "$SRC_TARGET_ID" \
  --arg bus "$DST_BUS_ARN" \
  --arg role "$ROLE_ARN" \
  --arg dlq "$DLQ_ARN" \
  '[{
    Id: $id,
    Arn: $bus,
    RoleArn: $role,
    DeadLetterConfig: {
      Arn: $dlq
    },
    RetryPolicy: {
      MaximumRetryAttempts: 0,
      MaximumEventAgeInSeconds: 60
    }
  }]' > source-target.json
```

### Step 2 — Attach Target

```bash
aws events put-targets \
  --rule "$SRC_RULE" \
  --event-bus-name "$SRC_BUS" \
  --targets file://source-target.json \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-target-created.json
```

### Step 3 — Verify Registration

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/source-target-created.json
```

Expected:

```text
true
```

### Step 4 — Retrieve Target

```bash
aws events list-targets-by-rule \
  --rule "$SRC_RULE" \
  --event-bus-name "$SRC_BUS" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-target-baseline.json
```

### Step 5 — Validate Bus, Role, and DLQ

```bash
jq -e \
  --arg bus "$DST_BUS_ARN" \
  --arg role "$ROLE_ARN" \
  --arg dlq "$DLQ_ARN" '
  [
    .Targets[]
    | select(
        .Arn == $bus
        and .RoleArn == $role
        and .DeadLetterConfig.Arn == $dlq
      )
  ]
  | length == 1
' evidence/source-target-baseline.json
```

Expected:

```text
true
```

### Retry Policy

```text
MaximumRetryAttempts = 0
MaximumEventAgeInSeconds = 60
```

This bounded configuration is used for the lab. Production systems should choose retry behavior based on availability requirements and the types of errors that may occur.

---

## 21. Establish Healthy Baseline — ORD-9001

### Step 1 — Create Baseline Event

```bash
jq -n \
  --arg bus "$SRC_BUS" \
  '[{
    Source: "com.lab09.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-9001",
      phase: "BASELINE",
      status: "CREATED"
    } | tojson),
    EventBusName: $bus
  }]' > baseline-event.json
```

### Step 2 — Publish from Account A

```bash
aws events put-events \
  --entries file://baseline-event.json \
  --profile "$SRC_PROFILE" \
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

### Step 4 — Receive from Account B

```bash
aws sqs receive-message \
  --queue-url "$DST_QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/baseline-receive.json
```

### Step 5 — Verify ORD-9001

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .detail.order_id == "ORD-9001"
        and .source == "com.lab09.orders"
      )
  ]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

Repeat the receive operation if necessary.

### Step 6 — Inspect Event Metadata

```bash
jq '
  .Messages[]?
  | .Body | fromjson
  | select(.detail.order_id == "ORD-9001")
  | {
      id,
      account,
      source,
      "detail-type": .["detail-type"],
      detail
    }
' evidence/baseline-receive.json
```

The original event details should be present.

### Step 7 — Delete Verified Message

```bash
export BASELINE_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .detail.order_id) == "ORD-9001"
    )
  | .ReceiptHandle
' evidence/baseline-receive.json)

test -n "$BASELINE_RECEIPT" || {
  echo "Baseline delivery not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$DST_QUEUE_URL" \
  --receipt-handle "$BASELINE_RECEIPT" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Baseline Verification Matrix

| Check | Expected |
|---|---|
| Source bus | Healthy |
| Source rule | ENABLED |
| Forwarding role | Authorized |
| Destination bus permission | Present |
| Destination rule | ENABLED |
| Destination queue | Healthy |
| ORD-9001 | Delivered across accounts |

**Do not inject the fault until ORD-9001 has been verified in Account B.**

---

## 22. Fault Injection — Remove Destination Permission

### Objective

Break destination event-bus authorization while keeping the source IAM role and both EventBridge rules unchanged.

### Step 1 — Back Up Destination Policy

Run against Account B.

```bash
aws events describe-event-bus \
  --name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-policy-before-fault.json
```

### Step 2 — Remove Cross-Account Permission

```bash
aws events remove-permission \
  --event-bus-name "$DST_BUS" \
  --statement-id "$PERMISSION_SID" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Policy After Fault

```bash
aws events describe-event-bus \
  --name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-policy-after-fault.json
```

### Step 4 — Verify Permission Is Missing

```bash
jq -e \
  --arg sid "$PERMISSION_SID" '
  if (.Policy == null or .Policy == "") then
    true
  else
    (.Policy | fromjson
     | [.Statement[] | select(.Sid == $sid)]
     | length == 0)
  end
' evidence/destination-policy-after-fault.json
```

Expected:

```text
true
```

### Step 5 — Verify Source Role Is Unchanged

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$ROLE_POLICY" \
  --profile "$SRC_PROFILE" \
  > evidence/source-role-during-fault.json
```

```bash
jq '.PolicyDocument' \
  evidence/source-role-during-fault.json
```

### Fault Result

```text
Account A Source Rule
        |
        v
IAM Role Allows PutEvents
        |
        v
Account B Event Bus
        |
        X
No Destination Authorization
        |
        v
Forwarding Failure
```

Allow the destination policy change to propagate before publishing the fault event.

---

## 23. Reproduce Cross-Account Failure — ORD-9002

### Step 1 — Create Fault Event

```bash
jq -n \
  --arg bus "$SRC_BUS" \
  '[{
    Source: "com.lab09.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-9002",
      phase: "CROSS_ACCOUNT_PERMISSION_FAILURE",
      status: "CREATED"
    } | tojson),
    EventBusName: $bus
  }]' > fault-event.json
```

### Step 2 — Record Incident Timestamp

```bash
export FAULT_TIME=$(date -u '+%Y-%m-%dT%H:%M:%SZ')

printf '%s\n' "$FAULT_TIME" \
  > evidence/fault-start.txt
```

### Step 3 — Publish in Account A

```bash
aws events put-events \
  --entries file://fault-event.json \
  --profile "$SRC_PROFILE" \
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

### Step 6 — Query Destination Queue

```bash
aws sqs receive-message \
  --queue-url "$DST_QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/fault-destination-receive.json
```

### Step 7 — Verify ORD-9002 Was Not Observed

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson?
    | select(.detail.order_id == "ORD-9002")
  ]
  | length == 0
' evidence/fault-destination-receive.json
```

Expected after the permission removal becomes effective:

```text
true
```

### Important

Successful publication to the source bus does not prove delivery to the destination bus.

An empty SQS poll alone does not conclusively establish an authorization failure.

Use the destination resource policy, source target configuration, and diagnostic DLQ as supporting evidence.

---

## 24. Investigate DLQ and CloudWatch Metrics

### Step 1 — Receive Diagnostic DLQ Message

Run against Account A.

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-attribute-names All \
  --message-system-attribute-names All \
  --wait-time-seconds 10 \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/fault-dlq-receive.json
```

### Step 2 — Inspect Full Messages

```bash
jq '.Messages[]?' \
  evidence/fault-dlq-receive.json
```

### Step 3 — Extract Error Attributes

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

Possible relevant classifications include:

```text
NO_PERMISSIONS
CROSS_ACCOUNT_INGESTION_FAILED
```

The actual error code depends on the failed delivery operation. Use the code returned by AWS rather than assuming one in advance.

### Step 5 — Inspect Error Message

```bash
jq -r '
  .Messages[]?
  | .MessageAttributes.ERROR_MESSAGE.StringValue
' evidence/fault-dlq-receive.json
```

Look for authorization failure details involving the destination event bus.

### Step 6 — Correlate the Failed Event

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

Expected if the event was delivered to the DLQ:

```text
true
```

Repeat the receive operation if the message is not yet available. Check DLQ authorization and EventBridge metrics if it remains absent.

### Step 7 — Configure CloudWatch Time Window

```bash
export START_TIME=$(date -u -d '60 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 8 — Query Source Rule Metrics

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
      Name=EventBusName,Value="$SRC_BUS" \
      Name=RuleName,Value="$SRC_RULE" \
    --start-time "$START_TIME" \
    --end-time "$END_TIME" \
    --period 60 \
    --statistics Sum \
    --profile "$SRC_PROFILE" \
    --region "$AWS_REGION" \
    > "evidence/source-metric-${METRIC}.json"
done
```

### Step 9 — Inspect Metrics

```bash
for METRIC in \
  TriggeredRules \
  Invocations \
  FailedInvocations \
  InvocationsSentToDlq \
  InvocationsFailedToBeSentToDlq
do
  echo "===== $METRIC ====="

  jq '.Datapoints' \
    "evidence/source-metric-${METRIC}.json"
done
```

### Metrics Interpretation

| Metric | Meaning |
|---|---|
| TriggeredRules | Source rule trigger activity |
| Invocations | Source target invocation activity |
| FailedInvocations | Failed target invocations |
| InvocationsSentToDlq | Failed events successfully transferred to DLQ |
| InvocationsFailedToBeSentToDlq | Failures transferring events into DLQ |

Metrics can be delayed and may combine baseline, fault, and recovery activity.

Inspect `AWS/EventsV2` or available metric dimensions where applicable if the classic metric query returns no datapoints.

---

## 25. Root Cause Investigation — Both Accounts

### Step 1 — Verify Source Rule

```bash
aws events describe-rule \
  --name "$SRC_RULE" \
  --event-bus-name "$SRC_BUS" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-rule-investigation.json
```

```bash
jq -e '.State == "ENABLED"' \
  evidence/source-rule-investigation.json
```

Expected:

```text
true
```

### Step 2 — Verify Source Forwarding Target

```bash
aws events list-targets-by-rule \
  --rule "$SRC_RULE" \
  --event-bus-name "$SRC_BUS" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-target-investigation.json
```

```bash
jq -e \
  --arg bus "$DST_BUS_ARN" \
  --arg role "$ROLE_ARN" '
  [
    .Targets[]
    | select(
        .Arn == $bus
        and .RoleArn == $role
      )
  ]
  | length == 1
' evidence/source-target-investigation.json
```

Expected:

```text
true
```

### Step 3 — Verify Source IAM Permission

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$ROLE_POLICY" \
  --profile "$SRC_PROFILE" \
  > evidence/source-iam-investigation.json
```

```bash
jq -e \
  --arg bus "$DST_BUS_ARN" '
  [
    .PolicyDocument.Statement[]
    | select(
        .Effect == "Allow"
        and .Action == "events:PutEvents"
        and .Resource == $bus
      )
  ]
  | length == 1
' evidence/source-iam-investigation.json
```

Expected:

```text
true
```

### Step 4 — Inspect Destination Bus Policy

```bash
aws events describe-event-bus \
  --name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-bus-investigation.json
```

```bash
jq -e \
  --arg sid "$PERMISSION_SID" '
  if (.Policy == null or .Policy == "") then
    true
  else
    (.Policy | fromjson
     | [.Statement[] | select(.Sid == $sid)]
     | length == 0)
  end
' evidence/destination-bus-investigation.json
```

Expected:

```text
true
```

### Step 5 — Verify Destination Receiving Rule

```bash
aws events describe-rule \
  --name "$DST_RULE" \
  --event-bus-name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-rule-investigation.json
```

```bash
jq -e '.State == "ENABLED"' \
  evidence/destination-rule-investigation.json
```

Expected:

```text
true
```

### Root Cause Summary

| Component | Finding |
|---|---|
| Source event bus | Healthy |
| Source forwarding rule | ENABLED |
| Source execution role | Healthy |
| Source target ARN | Correct |
| Destination event bus | Available |
| Destination resource policy | Missing Account A grant |
| Destination receiving rule | ENABLED |
| Destination SQS queue | Healthy |
| Root cause | Cross-account permission removed |

### Five Whys

**Why 1 — Why didn't ORD-9002 reach Account B?**

The cross-account forwarding request was not authorized.

**Why 2 — Why was authorization denied?**

The destination bus did not permit Account A to publish events.

**Why 3 — Why was the permission missing?**

The `AllowSourceAccountLab09` statement was removed during fault injection.

**Why 4 — Why didn't the source IAM role fix the problem?**

The source role controls the sender's permissions; the destination bus also requires the applicable resource-based authorization.

**Why 5 — How could this be prevented?**

Manage permissions using infrastructure as code, review cross-account access changes, monitor forwarding failures, and perform end-to-end delivery tests.

### Root Cause Diagram

```text
Destination Bus Policy Modified
             |
             v
Account A Permission Removed
             |
             v
Source Rule Matches Event
             |
             v
Forwarding IAM Role Authorized
             |
             v
Destination Bus Rejects Event
             |
             v
Cross-Account Delivery Failure
```

---

## 26. Remediation — Restore Cross-Account Permission

### Step 1 — Reauthorize Account A in Account B

```bash
aws events put-permission \
  --event-bus-name "$DST_BUS" \
  --action events:PutEvents \
  --principal "$SRC_ACCOUNT_ID" \
  --statement-id "$PERMISSION_SID" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Step 2 — Retrieve Repaired Bus Policy

```bash
aws events describe-event-bus \
  --name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-policy-restored.json
```

### Step 3 — Verify Cross-Account Authorization

```bash
jq -r '.Policy' \
  evidence/destination-policy-restored.json |
jq -e \
  --arg sid "$PERMISSION_SID" \
  --arg src "$SRC_ACCOUNT_ID" \
  --arg bus "$DST_BUS_ARN" '
  [
    .Statement[]
    | select(
        .Sid == $sid
        and .Effect == "Allow"
        and .Action == "events:PutEvents"
        and .Resource == $bus
        and (
          .Principal.AWS == ("arn:aws:iam::" + $src + ":root")
          or .Principal.AWS == $src
        )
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
Account A Forwarding Rule
             |
             v
Source IAM Role
events:PutEvents Allowed
             |
             v
Account B Event Bus Policy
Source Account Authorized
             |
             v
Cross-Account Forwarding Restored
```

Allow the permission update to propagate before verification.

---

## 27. Recovery Verification — ORD-9003

### Step 1 — Create Recovery Event

```bash
jq -n \
  --arg bus "$SRC_BUS" \
  '[{
    Source: "com.lab09.orders",
    DetailType: "OrderCreated",
    Detail: ({
      order_id: "ORD-9003",
      phase: "RECOVERY",
      status: "CREATED"
    } | tojson),
    EventBusName: $bus
  }]' > recovery-event.json
```

### Step 2 — Publish From Account A

```bash
aws events put-events \
  --entries file://recovery-event.json \
  --profile "$SRC_PROFILE" \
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

### Step 4 — Receive in Account B

```bash
aws sqs receive-message \
  --queue-url "$DST_QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/recovery-receive.json
```

### Step 5 — Verify ORD-9003

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | select(
        .detail.order_id == "ORD-9003"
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

Repeat the receive operation if necessary.

### Step 6 — Delete Verified Message

```bash
export RECOVERY_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .detail.order_id) == "ORD-9003"
    )
  | .ReceiptHandle
' evidence/recovery-receive.json)

test -n "$RECOVERY_RECEIPT" || {
  echo "Recovery not verified."
  exit 1
}

aws sqs delete-message \
  --queue-url "$DST_QUEUE_URL" \
  --receipt-handle "$RECOVERY_RECEIPT" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Verification Matrix

| Component | Baseline | Fault | Recovery |
|---|---|---|---|
| Source rule | ENABLED | ENABLED | ENABLED |
| Source role | Correct | Correct | Correct |
| Destination bus | Available | Available | Available |
| Destination permission | Present | Removed | Restored |
| Destination rule | ENABLED | ENABLED | ENABLED |
| Event | ORD-9001 | ORD-9002 | ORD-9003 |
| Delivery | Verified | Not observed | Verified |

### Important Recovery Note

Restoring the destination permission does not automatically replay an event already delivered to the source DLQ.

If ORD-9002 needs recovery, preserve its original payload and perform a separate approved event-recovery operation.

---

## 28. Cloud Security, Cost Management, and Cleanup

### Cloud Security Engineering Considerations

**Least Privilege:** Restrict the source forwarding role to `events:PutEvents` on the intended destination bus.

**Resource-Based Authorization:** Limit destination bus access to approved accounts or principals.

**Trust Policy:** Ensure only the appropriate EventBridge service can assume the forwarding role, with supported source restrictions.

**AWS Organizations:** Review service control policies and organization-level restrictions when troubleshooting permissions.

**DLQ Monitoring:** Monitor failed target invocations and unsuccessful DLQ deliveries.

**CloudTrail:** Audit EventBridge permission changes, IAM role modifications, and target changes.

**Encryption:** Apply appropriate KMS controls to event buses and SQS queues where required.

**Infrastructure as Code:** Manage both accounts with Terraform providers or CloudFormation deployments.

**Idempotency:** Design downstream consumers to safely handle duplicate or recovered messages.

**Security Boundaries:** Avoid unnecessarily granting cross-account administration permissions.

### Cost Considerations

| Resource | Possible Charges |
|---|---|
| Source EventBridge bus | Event ingestion |
| Destination EventBridge bus | Applicable event ingestion |
| Cross-account delivery | Applicable EventBridge event charges |
| Destination SQS queue | Requests and storage |
| Source DLQ | Requests and storage |
| CloudWatch | Applicable monitoring |

Consult current AWS pricing and remove unused resources.

### Save Environment Variables

```bash
cat > lab09-resources.env <<EOF
export SRC_PROFILE="$SRC_PROFILE"
export DST_PROFILE="$DST_PROFILE"
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export SRC_ACCOUNT_ID="$SRC_ACCOUNT_ID"
export DST_ACCOUNT_ID="$DST_ACCOUNT_ID"
export SRC_BUS="$SRC_BUS"
export SRC_RULE="$SRC_RULE"
export DST_BUS="$DST_BUS"
export DST_RULE="$DST_RULE"
export DST_QUEUE="$DST_QUEUE"
export DST_QUEUE_URL="$DST_QUEUE_URL"
export DLQ_NAME="$DLQ_NAME"
export DLQ_URL="$DLQ_URL"
export ROLE_NAME="$ROLE_NAME"
export ROLE_POLICY="$ROLE_POLICY"
export SRC_BUS_ARN="$SRC_BUS_ARN"
export SRC_RULE_ARN="$SRC_RULE_ARN"
export DST_BUS_ARN="$DST_BUS_ARN"
export DST_RULE_ARN="$DST_RULE_ARN"
export DST_QUEUE_ARN="$DST_QUEUE_ARN"
export DLQ_ARN="$DLQ_ARN"
export ROLE_ARN="$ROLE_ARN"
export SRC_TARGET_ID="$SRC_TARGET_ID"
export DST_TARGET_ID="$DST_TARGET_ID"
export PERMISSION_SID="$PERMISSION_SID"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab09-resources.env
```

Restore in a new shell:

```bash
source lab09-resources.env
```

### Cleanup Step 1 — Verify Ownership

Account A:

```bash
aws events list-tags-for-resource \
  --resource-arn "$SRC_BUS_ARN" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION"

aws iam list-role-tags \
  --role-name "$ROLE_NAME" \
  --profile "$SRC_PROFILE"
```

Account B:

```bash
aws events list-tags-for-resource \
  --resource-arn "$DST_BUS_ARN" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"

aws sqs list-queue-tags \
  --queue-url "$DST_QUEUE_URL" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

Also verify the source DLQ:

```bash
aws sqs list-queue-tags \
  --queue-url "$DLQ_URL" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION"
```

Confirm all resources belong to the Lab 09 project.

### Cleanup Step 2 — Preserve DLQ Evidence

```bash
aws sqs receive-message \
  --queue-url "$DLQ_URL" \
  --max-number-of-messages 10 \
  --message-attribute-names All \
  --wait-time-seconds 10 \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/dlq-final-receive.json
```

Inspect:

```bash
jq '.Messages[]?' evidence/dlq-final-receive.json
```

Recover any required failed events before deleting the DLQ.

### Cleanup Step 3 — Remove Source Forwarding Target

```bash
aws events remove-targets \
  --rule "$SRC_RULE" \
  --event-bus-name "$SRC_BUS" \
  --ids "$SRC_TARGET_ID" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/source-target-removed.json
```

Verify:

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/source-target-removed.json
```

### Cleanup Step 4 — Delete Source Rule and Bus

```bash
aws events delete-rule \
  --name "$SRC_RULE" \
  --event-bus-name "$SRC_BUS" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION"
```

```bash
aws events delete-event-bus \
  --name "$SRC_BUS" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION"
```

### Cleanup Step 5 — Delete Source IAM Policy and Role

```bash
aws iam delete-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "$ROLE_POLICY" \
  --profile "$SRC_PROFILE"
```

```bash
aws iam delete-role \
  --role-name "$ROLE_NAME" \
  --profile "$SRC_PROFILE"
```

### Cleanup Step 6 — Delete Source DLQ

Only after preserving required messages:

```bash
aws sqs delete-queue \
  --queue-url "$DLQ_URL" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION"
```

### Cleanup Step 7 — Remove Destination SQS Target

```bash
aws events remove-targets \
  --rule "$DST_RULE" \
  --event-bus-name "$DST_BUS" \
  --ids "$DST_TARGET_ID" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION" \
  > evidence/destination-target-removed.json
```

Verify:

```bash
jq -e '.FailedEntryCount == 0' \
  evidence/destination-target-removed.json
```

### Cleanup Step 8 — Delete Destination Rule

```bash
aws events delete-rule \
  --name "$DST_RULE" \
  --event-bus-name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Cleanup Step 9 — Remove Destination Bus Permission

```bash
aws events remove-permission \
  --event-bus-name "$DST_BUS" \
  --statement-id "$PERMISSION_SID" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Cleanup Step 10 — Delete Destination Bus

```bash
aws events delete-event-bus \
  --name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Cleanup Step 11 — Delete Destination Queue

```bash
aws sqs delete-queue \
  --queue-url "$DST_QUEUE_URL" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

### Cleanup Step 12 — Verify Deletion

Source Account:

```bash
aws events describe-event-bus \
  --name "$SRC_BUS" \
  --profile "$SRC_PROFILE" \
  --region "$AWS_REGION"

aws iam get-role \
  --role-name "$ROLE_NAME" \
  --profile "$SRC_PROFILE"
```

Destination Account:

```bash
aws events describe-event-bus \
  --name "$DST_BUS" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"

aws sqs get-queue-url \
  --queue-name "$DST_QUEUE" \
  --profile "$DST_PROFILE" \
  --region "$AWS_REGION"
```

Expected: resource-not-found responses after deletion completes.

### Cleanup Summary

| Resource | Account | Expected State |
|---|---|---|
| Source event bus | A | Deleted |
| Source forwarding rule | A | Deleted |
| Forwarding IAM role | A | Deleted |
| Source role policy | A | Deleted |
| Source diagnostic DLQ | A | Deleted |
| Destination event bus | B | Deleted |
| Destination receiving rule | B | Deleted |
| Destination bus permission | B | Removed |
| Destination SQS queue | B | Deleted |
| Local evidence | Local | Retained privately |

---

## 29. Interview Preparation

### Interview Questions and Answers

**Q1. What is cross-account Amazon EventBridge?**

An architecture that allows AWS accounts to exchange events using EventBridge event buses.

**Q2. Why does the source need an IAM role?**

New cross-account event-bus rule targets require an execution role authorizing forwarding.

**Q3. What action does the forwarding role require?**

`events:PutEvents` on the intended destination event bus.

**Q4. Why does the destination need a resource policy?**

The destination must independently authorize incoming events from the sender.

**Q5. What is `PutPermission`?**

An EventBridge operation that grants an account or organization permission to put events on an event bus.

**Q6. What is `RemovePermission`?**

An operation that removes a resource-policy permission statement.

**Q7. Why can source PutEvents succeed while forwarding fails?**

Publication to the source bus and forwarding to a destination target are separate operations.

**Q8. What service principal assumes the forwarding role?**

`events.amazonaws.com`.

**Q9. What happens if the source role permits PutEvents but the destination does not?**

Cross-account delivery can be denied.

**Q10. What is a source EventBridge DLQ?**

An SQS queue that preserves eligible failed target deliveries from the source forwarding rule.

**Q11. What is CROSS_ACCOUNT_INGESTION_FAILED?**

An EventBridge DLQ error classification associated with unsuccessful cross-account event ingestion.

**Q12. How do you inspect an EventBridge resource policy?**

Use `aws events describe-event-bus` and inspect its `Policy` field.

**Q13. How do you verify forwarding target configuration?**

Use `aws events list-targets-by-rule`.

**Q14. What happens if the destination receiving rule is disabled?**

Events may reach the destination bus without being forwarded to that disabled rule's target.

**Q15. How can AWS Organizations affect cross-account delivery?**

Applicable organizational policies can restrict otherwise permitted operations.

**Q16. What metrics help troubleshoot forwarding?**

EventBridge invocation-failure and DLQ metrics.

**Q17. Why is least privilege important?**

It reduces the risk of unauthorized event publication or resource access.

**Q18. How would Terraform manage both accounts?**

Use separate AWS provider configurations or aliases with appropriately scoped credentials.

**Q19. Does restoring a bus permission automatically replay failed events?**

No. Failed events already stored in a DLQ require a separate recovery process.

**Q20. How would you explain the incident in a Cloud Security Engineering interview?**

I built a cross-account EventBridge architecture using two AWS accounts. The source account contained a custom event bus, forwarding rule, IAM execution role, and diagnostic SQS DLQ. The destination account contained an event bus with a resource-based policy, a receiving rule, and an SQS target.

I confirmed healthy cross-account delivery by publishing ORD-9001 from Account A and receiving it in Account B.

Next, I deliberately removed the destination bus permission authorizing the source account.

ORD-9002 was accepted by the source bus, but the destination did not receive it. I investigated the source forwarding role, destination resource policy, EventBridge configuration, CloudWatch metrics, and diagnostic DLQ.

I identified the missing destination `events:PutEvents` permission as the root cause, restored the correct permission, and verified delivery using ORD-9003.

This demonstrated multi-account AWS architecture, IAM and resource-policy troubleshooting, least privilege, event-driven reliability, and production incident response.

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
│   ├── README.md
│   ├── .gitignore
│   ├── source-pattern.json
│   ├── destination-pattern.json
│   ├── source-role-trust.json
│   ├── source-role-policy.json
│   ├── source-target.json
│   ├── destination-target.json
│   ├── destination-queue-policy.json
│   ├── destination-queue-attributes.json
│   ├── dlq-policy.json
│   ├── dlq-attributes.json
│   ├── baseline-event.json
│   ├── fault-event.json
│   ├── recovery-event.json
│   ├── lab09-resources.env
│   │
│   └── evidence/
│       ├── source-bus-created.json
│       ├── source-bus-baseline.json
│       ├── destination-bus-created.json
│       ├── destination-bus-baseline.json
│       ├── destination-queue-created.json
│       ├── destination-queue-baseline.json
│       ├── destination-rule-created.json
│       ├── destination-rule-baseline.json
│       ├── destination-target-created.json
│       ├── destination-bus-authorized.json
│       ├── source-rule-created.json
│       ├── source-rule-baseline.json
│       ├── source-role-created.json
│       ├── source-role-policy-baseline.json
│       ├── source-dlq-created.json
│       ├── source-dlq-baseline.json
│       ├── source-target-created.json
│       ├── source-target-baseline.json
│       ├── baseline-publish.json
│       ├── baseline-receive.json
│       ├── destination-policy-before-fault.json
│       ├── destination-policy-after-fault.json
│       ├── source-role-during-fault.json
│       ├── fault-start.txt
│       ├── fault-publish.json
│       ├── fault-destination-receive.json
│       ├── fault-dlq-receive.json
│       ├── source-metric-TriggeredRules.json
│       ├── source-metric-Invocations.json
│       ├── source-metric-FailedInvocations.json
│       ├── source-metric-InvocationsSentToDlq.json
│       ├── source-metric-InvocationsFailedToBeSentToDlq.json
│       ├── source-rule-investigation.json
│       ├── source-target-investigation.json
│       ├── source-iam-investigation.json
│       ├── destination-bus-investigation.json
│       ├── destination-rule-investigation.json
│       ├── destination-policy-restored.json
│       ├── recovery-publish.json
│       ├── recovery-receive.json
│       ├── dlq-final-receive.json
│       ├── source-target-removed.json
│       └── destination-target-removed.json
│
└── 10-eventbridge-pipes-processing-failure/
```

### Recommended Public GitHub Structure

```text
09-eventbridge-cross-account-event-failure/
├── README.md
├── .gitignore
├── source-pattern.json
├── destination-pattern.json
├── baseline-event.json
├── fault-event.json
└── recovery-event.json
```

Generated account-specific policies, environment variables, and private incident evidence are excluded from public Git by default.

The README contains the complete commands needed to recreate those resources.

### Skills Demonstrated

- Multi-account AWS architecture.
- Amazon EventBridge.
- Cross-account event forwarding.
- Custom event buses.
- EventBridge rules.
- IAM execution roles.
- IAM trust policies.
- Resource-based permissions.
- `events:PutEvents`.
- `events.amazonaws.com`.
- Amazon SQS.
- Diagnostic DLQs.
- CloudWatch monitoring.
- AWS CLI profiles.
- AWS STS.
- Bash and jq.
- Controlled fault injection.
- Cross-account troubleshooting.
- Root cause analysis.
- Least-privilege remediation.
- Cloud Security Engineering.
- Multi-account resource cleanup.

### Lessons Learned

This lab demonstrates how cross-account EventBridge integrations depend on authorization in both AWS accounts.

We created separate source and destination event buses, configured an IAM forwarding role, attached appropriate resource-based policies, and implemented a diagnostic DLQ.

We first confirmed healthy delivery by publishing ORD-9001 in Account A and receiving it in Account B.

Next, we removed the destination bus permission authorizing Account A.

The source forwarding rule continued matching events and its IAM role retained the required identity-based permission.

However, the destination bus no longer authorized cross-account ingestion.

We investigated the failure using AWS CLI, IAM policy inspection, EventBridge configuration, CloudWatch metrics, and DLQ diagnostics.

We restored the destination authorization and verified recovery using ORD-9003.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-EB-009 |
| Scenario | Cross-Account Event Failure |
| Source Account | Account A |
| Destination Account | Account B |
| Source Bus | eb-lab09-source-bus |
| Destination Bus | eb-lab09-destination-bus |
| Forwarding Role | eb-lab09-forward-role |
| Source DLQ | eb-lab09-forward-dlq |
| Destination Queue | eb-lab09-received-events |
| Baseline Event | ORD-9001 |
| Baseline Result | Cross-account delivery verified |
| Fault Injection | Removed destination bus permission |
| Fault Event | ORD-9002 |
| Root Cause | Missing destination resource-based permission |
| Remediation | Restore events:PutEvents authorization |
| Recovery Event | ORD-9003 |
| Recovery Result | Cross-account delivery verified |
| Monitoring | CloudWatch and DLQ investigated |
| Security | Least-privilege permissions reviewed |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon EventBridge cross-account integration is an important feature for multi-account AWS environments.

However, successful event publication in the source account does not guarantee delivery to a destination account.

Cross-account event forwarding requires correctly configured source IAM permissions, destination event-bus authorization, enabled processing rules, and valid target permissions.

Cloud Engineers and Cloud Security Engineers must be able to inspect both accounts independently to isolate authorization problems.

**Key Takeaway:** When cross-account EventBridge delivery fails, verify both the source forwarding role's `events:PutEvents` permission and the destination event bus's resource-based policy.

---

## Official AWS Documentation

- [Sending and Receiving Events Between AWS Accounts](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-cross-account.html)
- [EventBridge Event Bus Permissions](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-event-bus-perms.html)
- [IAM Roles for EventBridge Targets](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-events-iam-roles.html)
- [EventBridge Targets](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-targets.html)
- [EventBridge Dead-Letter Queues](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-rule-dlq.html)
- [Troubleshooting EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-troubleshooting.html)
- [AWS CLI — PutPermission](https://docs.aws.amazon.com/cli/latest/reference/events/put-permission.html)
- [AWS CLI — RemovePermission](https://docs.aws.amazon.com/cli/latest/reference/events/remove-permission.html)
- [AWS CLI — PutTargets](https://docs.aws.amazon.com/cli/latest/reference/events/put-targets.html)
- [AWS CLI — PutEvents](https://docs.aws.amazon.com/cli/latest/reference/events/put-events.html)
- [AWS EventBridge Pricing](https://aws.amazon.com/eventbridge/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)