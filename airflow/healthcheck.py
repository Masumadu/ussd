from datetime import datetime, timedelta

import httpx

from airflow import DAG
from airflow.models import Variable
from airflow.operators.email_operator import EmailOperator
from airflow.operators.python_operator import PythonOperator

ussd_healthcheck_endpoint = Variable.get("ussd_healthcheck_endpoint")
notification_recipients = Variable.get("notification_recipients")
recipients = notification_recipients.split("|")


def healthcheck(task, **kwargs):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    failure = []
    with httpx.Client(verify=False) as client:
        try:
            response = client.get(ussd_healthcheck_endpoint, headers=headers)
            if response.status_code == 200:
                response_data = response.json()
                for key, obj in response_data.items():
                    if "failed" in obj.values():
                        failure.append((key, obj))
                if failure:
                    raise Exception(f"UssdConnectivityFailure({failure})")
            else:
                raise Exception(
                    f"UssdConnectivityFailure({response.status_code, response.text})"
                )
        except Exception as exc:
            kwargs["ti"].xcom_push(key="error_message", value=str(exc))
            raise


default_args = {
    "owner": "airflowadmin",
    "start_date": datetime(2025, 6, 13),
    "retries": 1,
    "retry_delay": timedelta(minutes=8),
    "email_on_failure": False,
    "email_on_retry": False,
    "retry_exponential_backoff": True,
}

template_message = """
USSD Connection Down  <br>
-------------------------------- <br>
Label: Monitoring of USSD Connection Alert <br>
Description: Newgas USSD Service cannot establish a connection to a third Party Service <br>

Kindly Check Error Message Via Link <br>
Log Link: <a href="{{ti.log_url}}">Link</a><br>

Error: {{ti.xcom_pull(key="error_message")}}
"""


with DAG(
    dag_id="ussd_healthcheck_monitoring",
    description="Monitors USSD Connectivity",
    default_args=default_args,
    schedule_interval="@hourly",
    catchup=False,
) as dag:
    check = PythonOperator(
        task_id="ussd_healthcheck", python_callable=healthcheck, provide_context=True
    )

    notify = EmailOperator(
        task_id="healthcheck_notification",
        to=recipients,
        subject="Ussd Connection Healthcheck",
        html_content=template_message,
        trigger_rule="all_failed",
    )

    check >> notify
