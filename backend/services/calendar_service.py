"""
Google Calendar Service
Handles OAuth2 and event creation via Google Calendar API
"""

import json
from datetime import datetime, timedelta
from typing import Optional, List
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from config import settings

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def _get_calendar_service(access_token: str):
    """Build a Google Calendar API service from an access token."""
    creds = Credentials(token=access_token)
    return build("calendar", "v3", credentials=creds)


async def create_event(
    title: str,
    start_time: str,
    end_time: Optional[str] = None,
    description: str = "",
    attendees: List[str] = None,
    access_token: str = None,
    calendar_id: str = "primary",
) -> dict:
    """
    Create a Google Calendar event.

    Args:
        title: Event title
        start_time: ISO 8601 datetime string
        end_time: ISO 8601 datetime string (defaults to start + 1 hour)
        description: Event description
        attendees: List of email addresses
        access_token: User's Google OAuth access token
        calendar_id: Calendar to add event to (default: primary)
    """
    # Default end time = start + 1 hour
    if not end_time:
        start_dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
        end_dt = start_dt + timedelta(hours=1)
        end_time = end_dt.isoformat()

    event_body = {
        "summary": title,
        "description": description,
        "start": {"dateTime": start_time, "timeZone": "Asia/Kolkata"},
        "end": {"dateTime": end_time, "timeZone": "Asia/Kolkata"},
    }

    if attendees:
        event_body["attendees"] = [{"email": email} for email in attendees]

    # If no access token (demo mode), return a mock event
    if not access_token:
        return {
            "id": "demo_event_123",
            "summary": title,
            "start": {"dateTime": start_time},
            "end": {"dateTime": end_time},
            "htmlLink": "https://calendar.google.com",
            "status": "confirmed",
            "demo": True,
            "note": "Connect Google Calendar in settings to create real events",
        }

    try:
        service = _get_calendar_service(access_token)
        event = service.events().insert(calendarId=calendar_id, body=event_body).execute()
        return {
            "id": event.get("id"),
            "summary": event.get("summary"),
            "start": event.get("start"),
            "end": event.get("end"),
            "htmlLink": event.get("htmlLink"),
            "status": event.get("status"),
        }
    except Exception as e:
        return {
            "error": str(e),
            "title": title,
            "start_time": start_time,
            "status": "failed",
        }


async def list_events(
    access_token: str,
    date_from: str = None,
    date_to: str = None,
    max_results: int = 10,
    calendar_id: str = "primary",
) -> list:
    """List upcoming Google Calendar events."""
    if not access_token:
        return []

    try:
        service = _get_calendar_service(access_token)
        now = datetime.utcnow().isoformat() + "Z"
        events_result = (
            service.events()
            .list(
                calendarId=calendar_id,
                timeMin=date_from or now,
                timeMax=date_to,
                maxResults=max_results,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        return events_result.get("items", [])
    except Exception as e:
        return [{"error": str(e)}]


def get_oauth_url(redirect_uri: str) -> str:
    """
    Generate Google OAuth2 authorization URL.
    User visits this URL to grant calendar access.
    """
    from google_auth_oauthlib.flow import Flow

    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=SCOPES,
        redirect_uri=redirect_uri,
    )
    auth_url, _ = flow.authorization_url(prompt="consent")
    return auth_url


async def get_free_slots(
    date_str: str,
    duration_minutes: int = 60,
    access_token: str = None,
    calendar_id: str = "primary",
) -> list:
    """
    Find free time slots on a given date.

    Args:
        date_str: Date in YYYY-MM-DD format
        duration_minutes: Required meeting duration
        access_token: Google OAuth token (optional — falls back to demo slots)

    Returns:
        List of free slot dicts: [{"start": ISO, "end": ISO, "label": "9:00 AM"}]
    """
    # Standard business hours slots as fallback
    standard_slots = [
        {"start": f"{date_str}T09:00:00", "end": f"{date_str}T10:00:00", "label": "9:00 AM"},
        {"start": f"{date_str}T10:00:00", "end": f"{date_str}T11:00:00", "label": "10:00 AM"},
        {"start": f"{date_str}T14:00:00", "end": f"{date_str}T15:00:00", "label": "2:00 PM"},
        {"start": f"{date_str}T15:00:00", "end": f"{date_str}T16:00:00", "label": "3:00 PM"},
        {"start": f"{date_str}T16:00:00", "end": f"{date_str}T17:00:00", "label": "4:00 PM"},
    ]

    if not access_token:
        return standard_slots

    try:
        service = _get_calendar_service(access_token)
        day_start = f"{date_str}T00:00:00Z"
        day_end = f"{date_str}T23:59:59Z"

        # Query freebusy
        body = {
            "timeMin": day_start,
            "timeMax": day_end,
            "items": [{"id": calendar_id}],
        }
        freebusy = service.freebusy().query(body=body).execute()
        busy_periods = freebusy.get("calendars", {}).get(calendar_id, {}).get("busy", [])

        # Find free windows in business hours (9 AM - 6 PM)
        free_slots = []
        slot_start = datetime.fromisoformat(f"{date_str}T09:00:00")
        day_end_dt = datetime.fromisoformat(f"{date_str}T18:00:00")
        duration = timedelta(minutes=duration_minutes)

        while slot_start + duration <= day_end_dt:
            slot_end = slot_start + duration
            # Check if this slot overlaps with any busy period
            is_free = True
            for busy in busy_periods:
                busy_start = datetime.fromisoformat(busy["start"].replace("Z", ""))
                busy_end = datetime.fromisoformat(busy["end"].replace("Z", ""))
                if not (slot_end <= busy_start or slot_start >= busy_end):
                    is_free = False
                    break

            if is_free:
                free_slots.append({
                    "start": slot_start.isoformat(),
                    "end": slot_end.isoformat(),
                    "label": slot_start.strftime("%-I:%M %p"),
                })

            slot_start += timedelta(minutes=30)

        return free_slots or standard_slots

    except Exception:
        return standard_slots

