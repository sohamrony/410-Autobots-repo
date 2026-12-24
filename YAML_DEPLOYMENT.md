# IICS GxP Code Reviewer - AWS Architecture Deployment Guide

This repository contains a CloudFormation template exported from the working AWS environment for the **IICS GxP Code Reviewer**.

> **Important:** the YAML in this repository was generated from an existing AWS environment using the CloudFormation IaC Generator. It accurately captures much of the current configuration, but it is **not yet a fully portable one-click template for a different AWS account or a brand-new environment**. See **Before deploying in a new environment** below.

---

## 1. Architecture

The intended runtime architecture is:

```text
User Browser
    |
    v
Amazon API Gateway (HTTP API)
    |
    v
AWS Lambda - 410-my-lambda
    |
    v
Amazon Bedrock
    |
    v
AI review response returned to browser
```

The API Gateway approach is intentional. The original Lambda Function URL design required public Function URL access and conflicted with organization guardrails around wildcard principals. The application was therefore moved behind API Gateway.

The desired invocation path is:

```text
Browser -> API Gateway -> Lambda -> Bedrock
```

and **not**:

```text
Browser -> Public Lambda Function URL -> Lambda
```

---

## 2. What the current YAML contains

The exported template currently contains resources for:

- AWS Lambda function: `410-my-lambda`
- API Gateway HTTP API: `410-my-api`
- API Gateway `GET /` route
- API Gateway `POST /` route
- Two API Gateway Lambda proxy integrations
- Lambda resource-based permissions for API Gateway invocation
- Lambda execution IAM role
- Lambda CloudWatch logging policy
- Bedrock invoke permissions
- An additional IAM role / EC2 instance profile captured by the IaC scan
- Legacy Lambda Function URL-related permission statements

The application Lambda is configured with:

```text
Runtime       : Python 3.12
Architecture  : x86_64
Memory        : 512 MB
Timeout       : 180 seconds
Handler       : lambda_function.lambda_handler
Function name : 410-my-lambda
```

The configured Bedrock model is:

```text
openai.gpt-oss-120b-1:0
```

---

## 3. API Gateway configuration captured in the template

The API is an **HTTP API** named:

```text
410-my-api
```

Routes:

```text
GET  /
POST /
```

Both routes use Lambda proxy integration with:

```text
Payload format version: 2.0
Integration type       : AWS_PROXY
Integration method     : POST
```

The routes currently have:

```text
AuthorizationType: NONE
```

That is acceptable for a controlled development/demo environment, but authentication should be added before real client or production assets are processed.

Recommended future architecture:

```text
Corporate SSO / OIDC
        |
        v
API Gateway JWT Authorizer
        |
        v
Lambda
        |
        v
Bedrock
```

---

## 4. IAM design

### API Gateway -> Lambda

Lambda invocation is granted to the AWS service principal:

```text
apigateway.amazonaws.com
```

This is the important change from the original public Lambda Function URL design.

The intended permission model is:

```text
Principal: apigateway.amazonaws.com
Action:    lambda:InvokeFunction
```

Do not replace this with:

```text
Principal: *
```

unless your AWS organization explicitly approves public invocation.

### Lambda -> Bedrock

The Lambda execution role contains a model-specific Bedrock permission for:

```text
arn:aws:bedrock:us-east-1::foundation-model/openai.gpt-oss-120b-1:0
```

Allowed actions are:

```text
bedrock:InvokeModel
bedrock:InvokeModelWithResponseStream
```

This is preferable to using `Resource: "*"` where organization guardrails require least-privilege IAM.

---

# Before deploying in a new environment

## 5. Important portability warning

The current YAML contains several values copied directly from the source AWS account. Examples include:

```text
AWS Account ID : 446205069645
API ID         : 6kq5h4p1k4
Lambda name    : 410-my-lambda
Lambda role    : 410-my-lambda-role-ous8gkar
```

It also contains hard-coded API Gateway integration identifiers such as:

```text
integrations/xb35im6
integrations/is6p73i
```

These values belong to the original environment.

Therefore, **do not assume this generated YAML can be uploaded unchanged into another AWS account and recreate the complete application correctly**.

For a reusable deployment template, these hard-coded identifiers should be replaced with CloudFormation references such as:

```yaml
ApiId: !Ref ApiGatewayV2Api
```

and route targets should reference the integrations created by the same stack rather than existing integration IDs.

---

## 6. Legacy Function URL permissions

The exported YAML still contains Lambda permissions related to Function URL invocation.

The current application architecture no longer requires the Lambda Function URL as the browser entry point.

For the clean reusable version of the template, remove the legacy Function URL permissions unless there is a separate approved requirement for them.

The target architecture should remain:

```text
API Gateway -> Lambda
```

---

## 7. Extra IAM resources captured by IaC Generator

The template also contains:

```text
IAM role:         410-my-role
IAM instance profile: 410-my-role
```

The role trust policy allows:

```text
ec2.amazonaws.com
```

This appears to be an EC2-related role captured during the IaC scan and is not required by the Lambda/API Gateway/Bedrock execution path described above.

Review it before deployment. If the application does not use it, remove both the role and instance profile from the reusable template.

---

## 8. Lambda deployment package

The generated template exposes multiple Lambda code-related parameters, including:

- ZIP source code
- S3 bucket
- S3 key
- S3 object version
- image URI
- KMS source key ARN

This is an artifact of the IaC Generator export.

For a repeatable deployment, choose **one** Lambda packaging approach.

### Recommended approach

Keep the Python source code in this GitHub repository:

```text
lambda_function.py
parser.py
reviewer.py
```

Create a deployment ZIP and upload it to an approved S3 deployment bucket, then configure CloudFormation with only the required S3 code properties:

```yaml
Code:
  S3Bucket: <deployment-bucket>
  S3Key: <deployment-package.zip>
```

Alternatively, convert the project to AWS SAM and use `CodeUri`.

---

# Deployment prerequisites

## 9. AWS permissions

Before deployment, confirm the target AWS account permits creation of:

- CloudFormation stacks
- Lambda functions
- API Gateway HTTP APIs
- IAM roles/policies
- Lambda resource-based permissions
- CloudWatch logs
- Bedrock model invocation permissions

Organization-level SCPs and permission boundaries cannot be overridden by this template.

---

## 10. Bedrock access

The current Lambda configuration expects:

```text
BEDROCK_MODEL_ID=openai.gpt-oss-120b-1:0
```

Before deployment:

1. Open **Amazon Bedrock** in `us-east-1`.
2. Confirm that the model is available to the target account.
3. If another model is required, update both:
   - the `BEDROCK_MODEL_ID` Lambda environment variable; and
   - the model ARN in the Lambda IAM policy.

Keeping those two values aligned is important.

---

# Deploying the current template

## 11. CloudFormation Console

For deployment into the **same environment**, or after the YAML has been cleaned for portability:

1. Open **AWS Console -> CloudFormation**.
2. Select **Create stack -> With new resources (standard)**.
3. Select **Upload a template file**.
4. Upload the YAML file from this repository.
5. Click **Next**.
6. Enter a stack name, for example:

```text
iics-code-reviewer
```

7. Supply the Lambda code parameters required by the finalized template.
8. Review IAM acknowledgements carefully.
9. Create the stack.
10. Monitor **CloudFormation -> Stack -> Events** until deployment completes.

Expected success state:

```text
CREATE_COMPLETE
```

---

## 12. AWS CLI deployment

Validate the template first:

```bash
aws cloudformation validate-template \
  --template-body file://IICS-Code-Reviewer-IaC-file-template-1790860705266.yaml \
  --region us-east-1
```

A typical deployment command is:

```bash
aws cloudformation deploy \
  --template-file IICS-Code-Reviewer-IaC-file-template-1790860705266.yaml \
  --stack-name iics-code-reviewer \
  --capabilities CAPABILITY_NAMED_IAM \
  --region us-east-1
```

If the template still contains generated Lambda code parameters, provide the required parameter overrides according to the packaging method you selected.

---

# Post-deployment validation

## 13. Verify Lambda

Open:

```text
AWS Console -> Lambda -> 410-my-lambda
```

Confirm:

```text
Runtime        Python 3.12
Memory         512 MB
Timeout        180 seconds
Handler        lambda_function.lambda_handler
BEDROCK_MODEL_ID = openai.gpt-oss-120b-1:0
```

---

## 14. Verify API Gateway

Open:

```text
AWS Console -> API Gateway -> 410-my-api
```

Confirm these routes exist:

```text
GET  /
POST /
```

Both should integrate directly with the Lambda function using payload format `2.0`.

---

## 15. Verify Lambda invocation permission

Open:

```text
Lambda -> Configuration -> Permissions -> Resource-based policy statements
```

Confirm API Gateway is allowed to invoke Lambda:

```text
Principal : apigateway.amazonaws.com
Action    : lambda:InvokeFunction
```

Avoid an unintended public permission using:

```text
Principal: *
```

---

## 16. Test the application

Open the API Gateway invoke URL in a browser.

The expected flow is:

```text
GET /
  -> Lambda
  -> HTML reviewer UI
```

Then:

```text
POST /
  -> Lambda
  -> Parse IICS XML
  -> Invoke Bedrock
  -> Return review results
```

Upload a test IICS `.xml` file and click **Review asset**.

A successful response should contain categories such as:

- Bugs
- Security
- Performance
- Best Practices
- Positives

---

# Troubleshooting

## 17. `{"message":"Internal Server Error"}`

Check whether Lambda was invoked:

```text
Lambda -> Monitor -> Invocations
```

If invocation count increases, API Gateway is reaching Lambda and the failure is likely inside the Lambda function.

Open:

```text
Lambda -> Monitor -> View CloudWatch logs
```

and inspect the latest log stream.

---

## 18. `Runtime.UserCodeSyntaxError`

The HTML UI is embedded in Python. If JavaScript is placed inside a Python f-string, literal braces must be escaped.

Incorrect inside an f-string:

```javascript
if (condition) {
    // code
}
```

Correct:

```javascript
if (condition) {{
    // code
}}
```

---

## 19. Bedrock `AccessDeniedException`

Verify:

1. The target account has access to the configured model.
2. `BEDROCK_MODEL_ID` is correct.
3. The IAM model ARN matches the configured model.
4. The Lambda execution role contains `bedrock:InvokeModel`.
5. No SCP or permission boundary blocks the action.

---

## 20. API Gateway cannot invoke Lambda

Verify the Lambda resource-based permission includes:

```text
Principal: apigateway.amazonaws.com
Action: lambda:InvokeFunction
```

Also check that the `SourceArn` corresponds to the API/stage/method being used.

---

# Source-control and deployment practice

## 21. GitHub is the source of truth

Do not use the Lambda console as the permanent source-code repository.

The preferred lifecycle is:

```text
Developer change
     |
     v
GitHub commit / pull request
     |
     v
Approved infrastructure + code
     |
     v
CloudFormation / SAM deployment
     |
     v
AWS environment
```

If an emergency code change is made directly in Lambda, immediately copy that change back into GitHub to prevent configuration drift.

---

# Production readiness checklist

Before processing real client assets:

- [ ] API Gateway is the browser-facing endpoint.
- [ ] Public Lambda Function URL access is disabled/not used.
- [ ] No unintended `Principal: "*"` permission exists.
- [ ] API Gateway Lambda permission uses `apigateway.amazonaws.com`.
- [ ] API authentication / corporate SSO has been added.
- [ ] Bedrock model access is approved.
- [ ] IAM policies follow least privilege.
- [ ] GitHub contains the current Lambda source code.
- [ ] The CloudFormation YAML has been cleaned of source-account IDs before cross-account deployment.
- [ ] Hard-coded API IDs and integration IDs have been replaced by CloudFormation references.
- [ ] Unused EC2 role / instance-profile resources have been removed if not required.
- [ ] Legacy Function URL permission resources have been removed if not required.
- [ ] No credentials or client XML assets are committed to GitHub.
- [ ] CloudWatch logging is enabled.
- [ ] Human review remains the approval step for AI-generated findings.

---

# Recommended next step

The current file is a useful **snapshot of the working AWS environment**. For true one-command or one-click replication, convert it into a clean portable CloudFormation/SAM template by:

1. Replacing hard-coded AWS account, API and integration identifiers with `Ref`, `GetAtt`, and `Sub` references.
2. Removing obsolete Function URL permissions.
3. Removing unrelated EC2 IAM resources.
4. Defining a single Lambda packaging method.
5. Adding a `$default` API Gateway stage if required by the target design.
6. Adding stack `Outputs` for the API URL and Lambda function name.
7. Parameterizing the Bedrock model ID and environment-specific values.

Once those changes are complete, deployment can be reduced to a standard CloudFormation/SAM command or a GitHub Actions workflow.
