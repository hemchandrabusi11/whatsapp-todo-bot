import os
import datetime
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
SPREADSHEET_NAME = 'Tasks'

class SheetsHelper:
    def __init__(self):
        self.creds = None
        self.service = None
        self.spreadsheet_id = None
        self._authenticate()
        
    def _authenticate(self):
        creds_file = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
        
        # Method 1: File path (Local development)
        if creds_file and os.path.exists(creds_file):
            try:
                self.creds = service_account.Credentials.from_service_account_file(
                    creds_file, scopes=SCOPES)
                self.service = build('sheets', 'v4', credentials=self.creds)
                return
            except Exception as e:
                print(f"Error authenticating with file: {e}")

        # Method 2: JSON Content in Env Var (Cloud deployment)
        # It's hard to upload files to some cloud providers, so we can paste the JSON content
        import json
        creds_json_str = os.getenv('GOOGLE_CREDENTIALS_JSON')
        if creds_json_str:
            try:
                creds_dict = json.loads(creds_json_str)
                self.creds = service_account.Credentials.from_service_account_info(
                    creds_dict, scopes=SCOPES)
                self.service = build('sheets', 'v4', credentials=self.creds)
                return
            except Exception as e:
                print(f"Error authenticating with JSON env var: {e}")

        print("Warning: Could not authenticate. Check GOOGLE_APPLICATION_CREDENTIALS file path or GOOGLE_CREDENTIALS_JSON env var.")

    def _find_spreadsheet_id(self):
        # In a real app, you might want to search for the sheet by name or have the ID in env
        # For this prototype, we'll implement a simple search or creation if not exists logic
        # But to keep it simple as per instructions, we assumes the user might provide it or we search.
        # Let's try to search for a sheet named 'Tasks'
        if not self.service:
            return None
            
        try:
            drive_service = build('drive', 'v3', credentials=self.creds)
            results = drive_service.files().list(
                q=f"name = '{SPREADSHEET_NAME}' and mimeType = 'application/vnd.google-apps.spreadsheet'",
                pageSize=1, fields="nextPageToken, files(id, name)").execute()
            items = results.get('files', [])
            if items:
                self.spreadsheet_id = items[0]['id']
                return self.spreadsheet_id
        except Exception as e:
            print(f"Error finding spreadsheet: {e}")
        return None

    def create_spreadsheet_if_not_exists(self):
        if self._find_spreadsheet_id():
            return self.spreadsheet_id
            
        if not self.service:
            return None

        try:
            spreadsheet = {
                'properties': {
                    'title': SPREADSHEET_NAME
                }
            }
            spreadsheet = self.service.spreadsheets().create(body=spreadsheet, fields='spreadsheetId').execute()
            self.spreadsheet_id = spreadsheet.get('spreadsheetId')
            
            # Add header row
            self.add_row(['Date', 'Task', 'Status'])
            return self.spreadsheet_id
        except Exception as e:
            print(f"Error creating spreadsheet: {e}")
            return None

    def add_task(self, task_text):
        if not self.spreadsheet_id:
            self.create_spreadsheet_if_not_exists()
            
        if not self.service or not self.spreadsheet_id:
            return "Error: Could not access Google Sheet."

        today = datetime.date.today().isoformat()
        values = [[today, task_text, 'Pending']]
        body = {'values': values}
        
        try:
            result = self.service.spreadsheets().values().append(
                spreadsheetId=self.spreadsheet_id, range='A:C',
                valueInputOption='USER_ENTERED', body=body).execute()
            return f"Task added: {task_text}"
        except HttpError as error:
            return f"An error occurred: {error}"

    def get_tasks(self):
        if not self.spreadsheet_id:
            self.create_spreadsheet_if_not_exists()
            
        if not self.service or not self.spreadsheet_id:
            return "Error: Could not access Google Sheet."

        try:
            result = self.service.spreadsheets().values().get(
                spreadsheetId=self.spreadsheet_id, range='A:C').execute()
            rows = result.get('values', [])
            if not rows:
                return "No tasks found."
            
            # Simple formatting
            response = "Here are your tasks:\n"
            for row in rows[1:]: # Skip header
                if len(row) >= 2:
                    response += f"- {row[1]} ({row[0]})\n"
            return response
        except HttpError as error:
            return f"An error occurred: {error}"
