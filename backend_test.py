import requests
import sys
import json
from datetime import datetime

class PixelTwinAPITester:
    def __init__(self, base_url="https://complete-website-4.preview.emergentagent.com/api"):
        self.base_url = base_url
        self.token = None
        self.user_id = None
        self.test_project_id = None
        self.tests_run = 0
        self.tests_passed = 0
        self.failed_tests = []

    def log_test(self, name, success, details=""):
        """Log test results"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED")
        else:
            print(f"❌ {name} - FAILED: {details}")
            self.failed_tests.append({"test": name, "error": details})

    def make_request(self, method, endpoint, data=None, files=None, expect_status=200):
        """Make HTTP request with proper headers"""
        url = f"{self.base_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'
        
        if files:
            headers.pop('Content-Type', None)  # Let requests set it for multipart

        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=30)
            elif method == 'POST':
                if files:
                    response = requests.post(url, files=files, data=data, headers=headers, timeout=30)
                else:
                    response = requests.post(url, json=data, headers=headers, timeout=30)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=30)
            else:
                return False, f"Unsupported method: {method}"

            success = response.status_code == expect_status
            if success:
                try:
                    return True, response.json()
                except:
                    return True, response.content
            else:
                return False, f"Status {response.status_code}: {response.text}"

        except Exception as e:
            return False, f"Request failed: {str(e)}"

    def test_auth_register(self):
        """Test user registration"""
        test_email = f"test_{datetime.now().strftime('%H%M%S')}@example.com"
        data = {
            "name": "Test User",
            "email": test_email,
            "password": "TestPass123!"
        }
        
        success, response = self.make_request('POST', 'auth/register', data, expect_status=200)
        if success and 'token' in response:
            self.token = response['token']
            self.user_id = response['user']['id']
            self.log_test("User Registration", True)
            return True
        else:
            self.log_test("User Registration", False, str(response))
            return False

    def test_auth_login(self):
        """Test user login with existing credentials"""
        # First register a user
        test_email = f"login_test_{datetime.now().strftime('%H%M%S')}@example.com"
        register_data = {
            "name": "Login Test User",
            "email": test_email,
            "password": "LoginTest123!"
        }
        
        success, _ = self.make_request('POST', 'auth/register', register_data, expect_status=200)
        if not success:
            self.log_test("Auth Login (Setup)", False, "Failed to create test user")
            return False

        # Now test login
        login_data = {
            "email": test_email,
            "password": "LoginTest123!"
        }
        
        success, response = self.make_request('POST', 'auth/login', login_data, expect_status=200)
        if success and 'token' in response:
            self.log_test("User Login", True)
            return True
        else:
            self.log_test("User Login", False, str(response))
            return False

    def test_auth_me(self):
        """Test get current user"""
        if not self.token:
            self.log_test("Get Current User", False, "No token available")
            return False
            
        success, response = self.make_request('GET', 'auth/me', expect_status=200)
        if success and 'id' in response:
            self.log_test("Get Current User", True)
            return True
        else:
            self.log_test("Get Current User", False, str(response))
            return False

    def test_create_project(self):
        """Test project creation"""
        if not self.token:
            self.log_test("Create Project", False, "No token available")
            return False
            
        data = {
            "name": "Test Project",
            "html_content": "<h1>Test HTML</h1>",
            "css_content": "h1 { color: blue; }"
        }
        
        success, response = self.make_request('POST', 'projects', data, expect_status=200)
        if success and 'id' in response:
            self.test_project_id = response['id']
            self.log_test("Create Project", True)
            return True
        else:
            self.log_test("Create Project", False, str(response))
            return False

    def test_get_projects(self):
        """Test get user projects"""
        if not self.token:
            self.log_test("Get Projects", False, "No token available")
            return False
            
        success, response = self.make_request('GET', 'projects', expect_status=200)
        if success and isinstance(response, list):
            self.log_test("Get Projects", True)
            return True
        else:
            self.log_test("Get Projects", False, str(response))
            return False

    def test_get_project(self):
        """Test get single project"""
        if not self.token or not self.test_project_id:
            self.log_test("Get Single Project", False, "No token or project ID available")
            return False
            
        success, response = self.make_request('GET', f'projects/{self.test_project_id}', expect_status=200)
        if success and 'id' in response:
            self.log_test("Get Single Project", True)
            return True
        else:
            self.log_test("Get Single Project", False, str(response))
            return False

    def test_update_project(self):
        """Test project update"""
        if not self.token or not self.test_project_id:
            self.log_test("Update Project", False, "No token or project ID available")
            return False
            
        data = {
            "name": "Updated Test Project",
            "html_content": "<h1>Updated HTML</h1>"
        }
        
        success, response = self.make_request('PUT', f'projects/{self.test_project_id}', data, expect_status=200)
        if success and 'id' in response:
            self.log_test("Update Project", True)
            return True
        else:
            self.log_test("Update Project", False, str(response))
            return False

    def test_duplicate_project(self):
        """Test project duplication"""
        if not self.token or not self.test_project_id:
            self.log_test("Duplicate Project", False, "No token or project ID available")
            return False
            
        success, response = self.make_request('POST', f'projects/{self.test_project_id}/duplicate', expect_status=200)
        if success and 'id' in response:
            self.log_test("Duplicate Project", True)
            return True
        else:
            self.log_test("Duplicate Project", False, str(response))
            return False

    def test_clone_website(self):
        """Test website cloning"""
        if not self.token:
            self.log_test("Clone Website", False, "No token available")
            return False
            
        data = {"url": "https://example.com"}
        
        success, response = self.make_request('POST', 'clone', data, expect_status=200)
        if success and 'id' in response:
            self.log_test("Clone Website", True)
            return True
        else:
            self.log_test("Clone Website", False, str(response))
            return False

    def test_ai_edit(self):
        """Test AI content editing"""
        if not self.token:
            self.log_test("AI Edit", False, "No token available")
            return False
            
        data = {
            "prompt": "Make the text more professional",
            "html_content": "<h1>Hello World</h1><p>This is a test.</p>"
        }
        
        success, response = self.make_request('POST', 'ai/edit', data, expect_status=200)
        if success and 'html_content' in response:
            self.log_test("AI Edit", True)
            return True
        else:
            self.log_test("AI Edit", False, str(response))
            return False

    def test_export_zip(self):
        """Test ZIP export"""
        if not self.token or not self.test_project_id:
            self.log_test("Export ZIP", False, "No token or project ID available")
            return False
            
        success, response = self.make_request('POST', f'export/zip/{self.test_project_id}', expect_status=200)
        if success:
            self.log_test("Export ZIP", True)
            return True
        else:
            self.log_test("Export ZIP", False, str(response))
            return False

    def test_export_html(self):
        """Test HTML export"""
        if not self.token or not self.test_project_id:
            self.log_test("Export HTML", False, "No token or project ID available")
            return False
            
        success, response = self.make_request('GET', f'export/html/{self.test_project_id}', expect_status=200)
        if success and 'html' in response:
            self.log_test("Export HTML", True)
            return True
        else:
            self.log_test("Export HTML", False, str(response))
            return False

    def test_delete_project(self):
        """Test project deletion"""
        if not self.token or not self.test_project_id:
            self.log_test("Delete Project", False, "No token or project ID available")
            return False
            
        success, response = self.make_request('DELETE', f'projects/{self.test_project_id}', expect_status=200)
        if success:
            self.log_test("Delete Project", True)
            return True
        else:
            self.log_test("Delete Project", False, str(response))
            return False

    def run_all_tests(self):
        """Run all API tests"""
        print(f"🚀 Starting PixelTwin Studio API Tests")
        print(f"📡 Testing against: {self.base_url}")
        print("=" * 60)

        # Authentication Tests
        print("\n🔐 Authentication Tests")
        self.test_auth_register()
        self.test_auth_login()
        self.test_auth_me()

        # Project Management Tests
        print("\n📁 Project Management Tests")
        self.test_create_project()
        self.test_get_projects()
        self.test_get_project()
        self.test_update_project()
        self.test_duplicate_project()

        # Website Cloning Tests
        print("\n🌐 Website Cloning Tests")
        self.test_clone_website()

        # AI Features Tests
        print("\n🤖 AI Features Tests")
        self.test_ai_edit()

        # Export Tests
        print("\n📤 Export Tests")
        self.test_export_zip()
        self.test_export_html()

        # Cleanup Tests
        print("\n🗑️ Cleanup Tests")
        self.test_delete_project()

        # Results Summary
        print("\n" + "=" * 60)
        print(f"📊 Test Results: {self.tests_passed}/{self.tests_run} passed")
        
        if self.failed_tests:
            print("\n❌ Failed Tests:")
            for test in self.failed_tests:
                print(f"  - {test['test']}: {test['error']}")
        
        success_rate = (self.tests_passed / self.tests_run) * 100 if self.tests_run > 0 else 0
        print(f"✨ Success Rate: {success_rate:.1f}%")
        
        return self.tests_passed == self.tests_run

def main():
    tester = PixelTwinAPITester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())