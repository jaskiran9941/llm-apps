"""
Email report builder and sender for Tesla inventory scanner.
"""

import logging
import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)

RECIPIENT_EMAIL = "Jaskiran.mdi@gmail.com"
TESLA_BASE_URL = "https://www.tesla.com"


def _vehicle_link(vehicle: dict) -> str:
    vin = vehicle.get("VIN", "")
    condition = vehicle.get("_condition", "new")
    if condition == "used":
        return f"{TESLA_BASE_URL}/used/{vin}"
    return f"{TESLA_BASE_URL}/my/order/{vin}"


def _format_price(price) -> str:
    if price is None:
        return "N/A"
    try:
        return f"${float(price):,.0f}"
    except (TypeError, ValueError):
        return str(price)


def _format_odometer(vehicle: dict) -> str:
    odometer = vehicle.get("Odometer")
    if odometer is None:
        return "0 mi (new)"
    odo_type = vehicle.get("OdometerType", "MI")
    if odo_type == "KM":
        miles = float(odometer) * 0.621371
        return f"{miles:,.0f} mi ({odometer:,.0f} km)"
    return f"{float(odometer):,.0f} mi"


def _vehicle_row(index: int, vehicle: dict) -> str:
    vin = vehicle.get("VIN", "N/A")
    year = vehicle.get("Year", "")
    trim = vehicle.get("TrimName", "N/A")
    price = _format_price(vehicle.get("Price"))
    odometer = _format_odometer(vehicle)
    city = vehicle.get("City", "")
    state = vehicle.get("StateProvince", "")
    condition = vehicle.get("_condition", "new").capitalize()
    location = f"{city}, {state}".strip(", ")
    link = _vehicle_link(vehicle)

    row_bg = "#f9f9f9" if index % 2 == 0 else "#ffffff"

    return f"""
    <tr style="background-color:{row_bg};">
      <td style="padding:10px;border-bottom:1px solid #eee;font-weight:bold;color:#cc0000;">{price}</td>
      <td style="padding:10px;border-bottom:1px solid #eee;">{year} Model Y {trim}</td>
      <td style="padding:10px;border-bottom:1px solid #eee;">{odometer}</td>
      <td style="padding:10px;border-bottom:1px solid #eee;">{location}</td>
      <td style="padding:10px;border-bottom:1px solid #eee;">{condition}</td>
      <td style="padding:10px;border-bottom:1px solid #eee;">
        <a href="{link}" style="color:#e82127;text-decoration:none;font-weight:bold;">View →</a>
      </td>
      <td style="padding:10px;border-bottom:1px solid #eee;font-size:11px;color:#888;">{vin}</td>
    </tr>"""


def build_html_report(vehicles: list[dict]) -> str:
    now = datetime.now().strftime("%B %d, %Y at %I:%M %p")
    count = len(vehicles)

    if count == 0:
        body = """
        <div style="text-align:center;padding:40px;color:#666;">
          <h2>No matching inventory found</h2>
          <p>No red Tesla Model Y Juniper (RWD/AWD, &lt;10k miles) currently available within 500 miles of Fremont, CA.</p>
          <p>Check back soon — inventory updates frequently.</p>
        </div>"""
    else:
        rows = "".join(_vehicle_row(i, v) for i, v in enumerate(vehicles))
        body = f"""
        <p style="color:#444;margin-bottom:20px;">
          Found <strong>{count} vehicle{"s" if count != 1 else ""}</strong> matching your criteria,
          sorted by price (lowest first).
        </p>
        <div style="overflow-x:auto;">
        <table style="width:100%;border-collapse:collapse;font-family:Arial,sans-serif;font-size:14px;">
          <thead>
            <tr style="background-color:#e82127;color:white;">
              <th style="padding:12px;text-align:left;">Price</th>
              <th style="padding:12px;text-align:left;">Trim</th>
              <th style="padding:12px;text-align:left;">Mileage</th>
              <th style="padding:12px;text-align:left;">Location</th>
              <th style="padding:12px;text-align:left;">Condition</th>
              <th style="padding:12px;text-align:left;">Link</th>
              <th style="padding:12px;text-align:left;">VIN</th>
            </tr>
          </thead>
          <tbody>
            {rows}
          </tbody>
        </table>
        </div>"""

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="font-family:Arial,sans-serif;max-width:900px;margin:0 auto;padding:20px;background:#fafafa;">
  <div style="background:white;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,0.1);overflow:hidden;">
    <div style="background:#e82127;padding:24px 28px;">
      <h1 style="margin:0;color:white;font-size:22px;">Tesla Model Y Juniper — Red Inventory Alert</h1>
      <p style="margin:6px 0 0;color:rgba(255,255,255,0.85);font-size:14px;">
        RWD &amp; AWD · &lt;10,000 miles · 500 mi radius from Fremont, CA · {now}
      </p>
    </div>
    <div style="padding:24px 28px;">
      {body}
    </div>
    <div style="padding:16px 28px;background:#f5f5f5;border-top:1px solid #eee;font-size:12px;color:#888;">
      This report is sent automatically every 2 hours. Prices and availability may change.
      <a href="https://www.tesla.com/inventory/new/my?PAINT=RED&zip=94538&range=500" style="color:#e82127;">
        View live inventory on Tesla.com →
      </a>
    </div>
  </div>
</body>
</html>"""


def send_email(vehicles: list[dict]) -> None:
    sender_email = os.environ["SENDER_EMAIL"]
    sender_password = os.environ["SENDER_PASSWORD"]
    smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))

    count = len(vehicles)
    subject = (
        f"Tesla Model Y Juniper — {count} Red {'Vehicle' if count == 1 else 'Vehicles'} Available"
        if count > 0
        else "Tesla Model Y Juniper — No Red Inventory Found"
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender_email
    msg["To"] = RECIPIENT_EMAIL

    html_body = build_html_report(vehicles)
    msg.attach(MIMEText(html_body, "html"))

    logger.info("Sending email to %s via %s:%d ...", RECIPIENT_EMAIL, smtp_host, smtp_port)
    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.ehlo()
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, RECIPIENT_EMAIL, msg.as_string())

    logger.info("Email sent successfully.")
