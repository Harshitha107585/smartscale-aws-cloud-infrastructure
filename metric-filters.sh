#!/usr/bin/env bash
# Run from an authorized AWS CLI session after creating the log group.
set -euo pipefail
region=us-east-1
while read -r event metric; do
  aws logs put-metric-filter --region "$region" --log-group-name /smartscale/application --filter-name "smartscale-${metric}" --filter-pattern "{ \$.event = \"${event}\" }" --metric-transformations "metricName=${metric},metricNamespace=SmartScale/Application,metricValue=1,defaultValue=0"
done <<'METRICS'
HTTP_REQUEST RequestCount
LOGIN_SUCCESS SuccessfulLogins
LOGIN_FAILURE FailedLogins
REGISTRATION_SUCCESS TotalRegistrations
FILE_UPLOAD FileUploads
FILE_DOWNLOAD_REQUEST DownloadRequests
UPLOAD_FAILURE UploadFailures
APPLICATION_ERROR ApplicationErrors
NOTIFICATION_FAILURE NotificationFailures
METRICS
