# SmartScale – Highly Available, Auto-Scalable AWS Cloud Infrastructure

A hands-on cloud computing project focused on building a highly available, scalable and fault-tolerant web application infrastructure using Amazon Web Services (AWS).

## Project Overview

**SmartScale** is a cloud-hosted web application designed to demonstrate how AWS services work together to provide application hosting, load balancing, automatic scaling, storage, database management and infrastructure monitoring.

The project includes a web application where users can register, log in and manage documents, supported by AWS cloud infrastructure.

## Architecture & AWS Services

The project uses the following AWS services:

| AWS Service | Purpose |
|---|---|
| Amazon EC2 | Hosts the application |
| Amazon VPC | Provides network isolation |
| Application Load Balancer | Distributes incoming traffic |
| Auto Scaling Group | Manages EC2 instance capacity |
| Amazon S3 | Stores uploaded documents |
| Amazon DynamoDB | Stores application data |
| Amazon CloudWatch | Monitors infrastructure metrics |
| Amazon SNS | Supports alert notifications |
| AWS IAM | Manages permissions and access |
| AWS Systems Manager | Supports instance management |

## Key Features

- User registration and authentication.
- Document upload, download and deletion.
- Application hosting on Amazon EC2.
- Traffic distribution using Application Load Balancer.
- Auto Scaling configuration with a minimum capacity of 2 and maximum capacity of 6 instances.
- S3-based document storage.
- DynamoDB-based application data management.
- CloudWatch monitoring dashboard.
- CPU utilization and unhealthy-host alarms.
- IAM-based access management.

## Technology Stack

- **Cloud Platform:** Amazon Web Services (AWS)
- **Backend:** Python, FastAPI
- **Application Server:** Uvicorn
- **Web Server:** NGINX
- **Database:** Amazon DynamoDB
- **Object Storage:** Amazon S3
- **Monitoring:** Amazon CloudWatch
- **Version Control:** Git and GitHub

## Project Screenshots

### 1. SmartScale Web Application

The application interface with user authentication and document management features.

![SmartScale Website](images/website.png)

### 2. Amazon EC2 Instances

EC2 instances used to host the SmartScale application.

![EC2 Instances](images/instances.png)

### 3. Auto Scaling Group

Auto Scaling configuration used to manage application instance capacity.

![Auto Scaling](images/autoscaling.png)

### 4. Launch Template

Launch template containing the configuration used when creating EC2 instances.

![Launch Template](images/launchtemplate.png)

### 5. Application Load Balancer

Application Load Balancer configured to distribute incoming application traffic.

![Load Balancer](images/loadbalancer.png)

### 6. Target Group

Target group used to register and monitor application instances.

![Target Group](images/targetgroup.png)

### 7. Amazon S3

S3 storage used for application document storage.

![Amazon S3](images/s3.png)

### 8. Amazon DynamoDB Tables

DynamoDB tables used to store application users, documents and sessions.

![DynamoDB Tables](images/tables.png)

### 9. CloudWatch Dashboard

CloudWatch dashboard displaying infrastructure monitoring metrics, including CPU utilization, memory usage, disk usage and healthy host count.

![CloudWatch Dashboard](images/cloudwatch-dashboard.png)

## Learning Outcomes

Through this project, I gained practical experience in:

- Designing and configuring AWS cloud infrastructure.
- Understanding VPC networking and security groups.
- Deploying applications on EC2.
- Configuring load balancing and Auto Scaling.
- Integrating S3 and DynamoDB.
- Monitoring infrastructure using CloudWatch.
- Creating alarms and understanding cloud troubleshooting.
- Managing AWS resources and permissions.

## Project Status

The hands-on implementation and demonstration of the SmartScale project have been completed. The AWS infrastructure was used for testing and demonstration and was subsequently cleaned up to avoid ongoing resource charges.

## Author

Created as a hands-on cloud computing and DevOps learning project.

**SmartScale – Building scalable and reliable cloud infrastructure with AWS.**

