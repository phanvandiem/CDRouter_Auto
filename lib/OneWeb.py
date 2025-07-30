# -*- coding: utf-8 -*-
# python-dasan-oneweb
# A Python API to interact with Oneweb

import base64
import json
import time
import types
from datetime import datetime
from pprint import pprint

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from .utils import *


class OneWeb():
    """Connection object to interact with the Oneweb server."""
    def __init__(self, ip='192.168.1.1', http_port=80, https_port=443, user="admin", 
                    passwd="", url="/dm", timeout=120, ssl=False, verify=False, base64_encoded=True):

        self.ip = ip
        self.http_port = http_port
        self.https_port = https_port
        self.bearer = None
        self.headers = None
        self.headers_post = None
        self.csrftoken = None
        self.username = user
        self.password = passwd
        self.api_url = url
        self.use_ssl = ssl
        self.ssl_verify = verify
        self.timeout = timeout
        self.base_url = ""
        self.web_session = None
        self.base64_encoded = base64_encoded
        self.__set_base_url__()
        self.__create_web_session__()

    def __del__(self):
        if self.web_session is not None:
            self.web_session.close()

    def __set_base_url__(self):
        if not self.use_ssl:
            self.base_url = "http://" + self.ip + ":" + str(self.http_port) +self.api_url
        else:
            self.base_url = "https://" + self.ip + ":" + str(self.https_port) +self.api_url

    def __create_web_session__(self) -> bool:
        """
        Create and configure a new web session and authenticate with the OneWeb API.
        
        Returns:
            bool: True if session creation and authentication were successful, False otherwise
        """
        try:
            if self.web_session is None:
                print("Creating new web session...")
                self.web_session = requests.Session()
                
                # Configure SSL verification if using HTTPS
                if self.use_ssl:
                    self.web_session.verify = self.ssl_verify
                    if not self.ssl_verify:
                        print("Warning: SSL verification is disabled")
            
            # Attempt to authenticate
            auth_success = self.__set_auth_bearer__()
            if not auth_success:
                print("Failed to authenticate with the OneWeb API")
                return False
                
            return True
            
        except requests.exceptions.HTTPError as e:
            print(f"HTTP Error during session creation: {e}")
            if hasattr(e.response, 'status_code'):
                print(f"Status code: {e.response.status_code}")
            return False
            
        except requests.exceptions.ConnectionError as e:
            print(f"Failed to connect to {self.base_url}")
            print(f"Error: {e}")
            return False
            
        except requests.exceptions.Timeout as e:
            print(f"Connection to {self.base_url} timed out after {self.timeout} seconds")
            return False
            
        except requests.exceptions.RequestException as e:
            print(f"An unexpected error occurred during session creation: {e}")
            return False

    def __login__(self) -> bool:
        """
        Authenticate with the OneWeb API and set the bearer token.
        
        Returns:
            bool: True if login is successful, False otherwise
        """
        if not all([self.username, self.password]):
            print("Error: Username and password are required for login")
            return False
            
        print("Logging in to Oneweb API...")
        login_url = f"{self.base_url}/sys/"
        
        try:
            # Get the login URL to prepare the captcha and other parameters
            rsp_login = self.web_session.get(login_url, params={'cmd': 'Login'}, timeout=10, verify=False)
            rsp_login.raise_for_status()  # Raise HTTPError for bad responses
            try:
                rsp_login = rsp_login.json()
                customer = rsp_login['Login']["data"]["customer"]
                imgdata = rsp_login['Login']["data"]["value"]
                if imgdata == "":
                    print(f"No captcha required for customer {customer}")
                    captcha_key = ""  # No captcha needed
                else:
                    print(f"Captcha required for customer {customer}")
                    captcha_key = lookup_captcha_data(imgdata)
                    if captcha_key is not None:
                        print(f"Captcha key found: {captcha_key}")
                    else:
                        print("Captcha key not found in captcha_image_data.json")
                        return False
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                print(f"Failed to parse login response: {e}")
                return False

            # Prepare login data
            if self.base64_encoded:
                passwdbase64 = base64.b64encode(
                    self.password.encode('utf-8')
                ).decode('utf-8')
            else:
                passwdbase64 = self.password
            
            login_payload = {
                "Login": {
                    "data": {
                        "username": self.username,
                        "password": passwdbase64,
                        "captcha": captcha_key
                    }
                }
            }
            
            headers = {'Content-Type': 'application/json'}
            
            # Make the login request
            response = self.web_session.post(
                login_url,
                headers=headers,
                params={'cmd': 'Login'},
                data=json.dumps(login_payload).encode('utf-8'),
                timeout=self.timeout
            )
            response.raise_for_status()  # Raise HTTPError for bad responses
            
            # Parse the response
            try:
                data = response.json()
                # print(f"DEBUG: {data}")
                self.bearer = data["Login"]["data"]["login"]["authenticatedToken"]
                
                # Update headers with the new bearer token
                self.headers = self.headers_post = {
                    'Content-Type': 'application/json',
                    'Authorization': f'Bearer {self.bearer}'
                }
                
                print("Login successful")
                return True
                
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                print(f"Failed to parse login response: {e}")
                return False
                
        except requests.exceptions.HTTPError as e:
            print(f"HTTP Error during login: {e}")
            if hasattr(e.response, 'status_code') and e.response.status_code == 401:
                print("Invalid username or password")
            return False
            
        except requests.exceptions.ConnectionError as e:
            print(f"Connection Error: Could not connect to {self.base_url}")
            return False
            
        except requests.exceptions.Timeout as e:
            print(f"Login request timed out after {self.timeout} seconds")
            return False
            
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return False

    def __set_auth_bearer__(self) -> bool:
        """
        Set or validate the authentication bearer token.
        Returns:
            bool: True if authentication is successful or already valid, False otherwise
        """
        if self.bearer is None:
            try:
                self.__login__()
                return True
            except Exception as e:
                print(f"Login failed: {e}")
                return False

        params = {'objs': 'DeviceInfo', 'page': 'StatusPage-DeviceInfo'}
        url = f"{self.base_url}/tr98/"
        
        try:
            # Add timeout to prevent hanging requests
            response = self.web_session.get(
                url,
                headers=self.headers,
                params=params,
                timeout=10
            )
            response.raise_for_status()  # Raises HTTPError for bad responses
            
            # Safely parse the response
            try:
                response_data = response.json()
                status_code = str(response_data.get("DeviceInfo", {}).get("status_code", ""))
                
                if status_code != "200":
                    print("Session expired. Attempting to log in again...")
                    self.__login__()
                return True
                    
            except (json.JSONDecodeError, KeyError, AttributeError) as e:
                print(f"Failed to parse server response: {e}")
                return False
                
        except requests.exceptions.HTTPError as e:
            print(f"HTTP Error: {e}")
        except requests.exceptions.ConnectionError as e:
            print(f"Connection Error: {e}")
        except requests.exceptions.Timeout as e:
            print(f"Request timed out: {e}")
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            
        return False

    def __logout__(self):
        if self.bearer is not None:    
            # Try to get something to validate the current bearer (still valid or not)
            ret = True
            params = {'objs' : 'DeviceInfo', 'page': 'StatusPage-DeviceInfo'}
            try:
                rsp = self.web_session.get(self.base_url+"/tr98/", headers=self.headers, params=params)
                rsp_code = json.loads(rsp.content)["DeviceInfo"]["status_code"]
                # If the response code is 200, then bearer is still valid. If not, login again
                if str(rsp_code) != "200": 
                    print ("The current session is expired, no need to logout...")
                else:
                    print ('Logging out from Oneweb API...')
                    params = {'cmd': 'Logout'}
                    rsp = self.web_session.get(self.base_url+"/sys/", headers=self.headers, params=params, timeout=self.timeout)
                    rsp_code = json.loads(rsp.content)["Logout"]["status_code"]
                    if str(rsp_code) == "200":
                        print ("Logged out successfully!")
                    else:
                        print ("Something went wrong, please check again...")
                        ret = False
            except requests.exceptions.ConnectionError as err:
                print("Connection:\nConnectionError: " + str(err) + "\nCould not connect to server.\n")
                ret = False
            except requests.exceptions.HTTPError as err:
                print("Connection:\nHTTPError: " + str(err) + "\n")
                ret = False
        return ret         
    # -----------------------------------------------------------------------------------------------------------------------------
    def __request_get(self, url, params, **kwargs):
        """
        Make a GET request to the OneWeb API.
        
        Args:
            url (str): The API endpoint URL
            params (dict): Query parameters
            **kwargs: Additional arguments
            
        Returns:
            dict: JSON response data or None if request failed
        """
        try:
            # Ensure authentication token is valid
            if not self.__set_auth_bearer__():
                print("Failed to authenticate request")
                return None
                
            # Make request with timeout and headers
            response = self.web_session.get(
                self.base_url + url,
                timeout=self.timeout,
                headers=self.headers,
                params=params
            )
            response.raise_for_status()
            
            # Parse JSON response
            try:
                return response.json()
            except json.JSONDecodeError as e:
                print(f"Failed to parse JSON response: {e}")
                return None
                
        except requests.exceptions.HTTPError as e:
            print(f"HTTP Error: {e}")
            if hasattr(e.response, 'status_code'):
                print(f"Status code: {e.response.status_code}")
                
        except requests.exceptions.ConnectionError as e:
            print(f"Connection Error: Could not connect to {self.base_url}")
            print(f"Error details: {e}")
            
        except requests.exceptions.Timeout as e:
            print(f"Request timed out after {self.timeout} seconds")
            
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            
        return None

    def __request_get_token(self, url, params, **kwargs):
        """
        Get CSRF token from server response headers.
        
        Args:
            url (str): The API endpoint URL
            params (dict): Query parameters
            **kwargs: Additional arguments
            
        Returns:
            str: CSRF token if successful, None otherwise
        """
        try:
            # Ensure authentication is valid
            if not self.__set_auth_bearer__():
                print("Failed to authenticate request")
                return None
                
            # Make request with timeout
            response = self.web_session.get(
                self.base_url + url,
                timeout=self.timeout,
                headers=self.headers,
                params=params
            )
            response.raise_for_status()
            
            # Get CSRF token from headers
            csrf_token = response.headers.get('csrf')
            if not csrf_token:
                print("No CSRF token found in response headers")
                return None
                
            # Update headers with CSRF token
            self.csrftoken = csrf_token
            self.headers_post['X-Csrf-Token'] = csrf_token
            # print(f"CSRF token obtained: {csrf_token}")
            
            return csrf_token
            
        except requests.exceptions.HTTPError as e:
            print(f"HTTP Error: {e}")
            if hasattr(e.response, 'status_code'):
                print(f"Status code: {e.response.status_code}")
                
        except requests.exceptions.ConnectionError as e:
            print(f"Connection Error: Could not connect to {self.base_url}")
            print(f"Error details: {e}")
            
        except requests.exceptions.Timeout as e:
            print(f"Request timed out after {self.timeout} seconds")
            
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            
        return None

    def __request_post(self, url, params, data=None, **kwargs):
        """
        Make a POST request to the OneWeb API.
        
        Args:
            url (str): The API endpoint URL
            params (dict): Query parameters
            data (dict): Request payload
            **kwargs: Additional arguments
                manualcsrf (str, optional): Manual CSRF token
                files (dict, optional): Files to upload
            
        Returns:
            dict: JSON response data or None if request failed
        """
        try:
            # Ensure authentication token is valid
            if not self.__set_auth_bearer__():
                print("Failed to authenticate request")
                return None
                
            # Check if manualcsrf is provided in kwargs
            if kwargs.get('manualcsrf'):
                # If CSRF token is provided, update headers
                self.headers_post['X-Csrf-Token'] = kwargs['manualcsrf']
            else:
                # Get CSRF token for POST request if not manually provided
                if not self.__request_get_token(url, params):
                    print("Failed to get CSRF token")
                    return None
            
            # Handle file uploads if present
            if kwargs.get('files'):
                self.headers_post.pop('Content-Type', None)
                response = self.web_session.post(
                    self.base_url + url,
                    params=params,
                    files=kwargs['files'],
                    headers=self.headers_post,
                    timeout=self.timeout
                )
            else:
                # Prepare request data
                json_data = json.dumps(data).encode("utf-8")
                
                # Make POST request with timeout and headers
                response = self.web_session.post(
                    self.base_url + url,
                    params=params,
                    data=json_data,
                    headers=self.headers_post,
                    timeout=self.timeout
                )
                
            response.raise_for_status()
            
            # Parse JSON response
            try:
                json_response = response.json()
                print(json_response)
                return json_response
            except json.JSONDecodeError as e:
                print(f"Failed to parse JSON response: {e}")
                return None
                
        except requests.exceptions.HTTPError as e:
            print(f"HTTP Error: {e}")
            if hasattr(e.response, 'status_code'):
                print(f"Status code: {e.response.status_code}")
                
        except requests.exceptions.ConnectionError as e:
            print(f"Connection Error: Could not connect to {self.base_url}")
            print(f"Error details: {e}")
            
        except requests.exceptions.Timeout as e:
            print(f"Request timed out after {self.timeout} seconds")
            
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            
        return None

    def __request_delete(self, url, params, data=None, **kwargs):
        """
        Make a DELETE request to the OneWeb API.
        
        Args:
            url (str): The API endpoint URL
            params (dict): Query parameters
            data (dict): Request payload
            **kwargs: Additional arguments
            
        Returns:
            dict: JSON response data or None if request failed
        """
        try:
            # Ensure authentication token is valid
            if not self.__set_auth_bearer__():
                print("Failed to authenticate request")
                return None
                
            # Get CSRF token for DELETE request 
            if not self.__request_get_token(url, params):
                print("Failed to get CSRF token")
                return None
                
            # Prepare request data
            json_data = json.dumps(data).encode("utf-8")
            
            # Make DELETE request with timeout and headers
            response = self.web_session.delete(
                self.base_url + url,
                params=params,
                data=json_data,
                headers=self.headers_post,
                timeout=self.timeout
            )
            response.raise_for_status()
            
            # Parse JSON response
            try:
                return response.json()
            except json.JSONDecodeError as e:
                print(f"Failed to parse JSON response: {e}")
                return None
                
        except requests.exceptions.HTTPError as e:
            print(f"HTTP Error: {e}")
            if hasattr(e.response, 'status_code'):
                print(f"Status code: {e.response.status_code}")
                
        except requests.exceptions.ConnectionError as e:
            print(f"Connection Error: Could not connect to {self.base_url}")
            print(f"Error details: {e}")
            
        except requests.exceptions.Timeout as e:
            print(f"Request timed out after {self.timeout} seconds")
            
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            
        return None

    # -----------------------------------------------------------------------------------------------------------------------------
    """ methods for get """
    def ont_get_device_info(self, **kwargs): # __request_get
        """Get the device information"""
        params = {'objs':'DeviceInfo', 'page':'StatusPage-DeviceInfo'}
        return self.__request_get("/tr98/", params)['DeviceInfo']['data']

    # -----------------------------------------------------------------------------------------------------------------------------
    """ methods for set """
    def ont_set_common(self, url, params, node, kwmap, data, **kwargs):
        if type(data[node]['data'])==list:
            for arg in kwargs:
                data[node]['data'][0][kwmap[arg]] = kwargs[arg]
        else:
            for arg in kwargs:
                data[node]['data'][kwmap[arg]] = kwargs[arg]
        print (data)
        rsp = self.__request_post(url, params, data)
        # print (rsp)
        if rsp[node]['status_code'] == 200 and 'error' not in rsp[node]:
            print ("Setting configuration successfully!")
            return True
        else:
            print ("Oops...Something went wrong, setting configuration failed!")
            return False
    # -----------------------------------------------------------------------------------------------------------------------------
    def ont_easy_page_set_pppoe_account(self, **kwargs): 
        """
        Configure PPPoE account settings in Easy Setup page.
        
        Args:
            **kwargs: Variable keyword arguments
                username (str): PPPoE username
                password (str): PPPoE password
                
        Returns:
            bool: True if successful, False otherwise
        """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = "WANPPPConnection"
        kwmap = {'username': 'username', 'password': 'password'} 
        data = {"WANPPPConnection": {"data": [{"iid": 0}]}}
        
        # Check if at least one parameter is provided
        if not any(param in kwargs for param in kwmap):
            print("Error: At least one parameter (username or password) must be provided")
            return False
            
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_easy_page_set_lan_dhcp_server(self, **kwargs): #__request_post_test_done
        """   """
        params = {'api': 'DhcpServerConfiguration', 'page': 'EasySetupPage'}
        node="DhcpServerConfiguration"
        kwmap = {'enable': 'DHCPServerEnable', 'leasetime': 'DHCPLeaseTime'} 
        data = {"DhcpServerConfiguration":{"data":{}}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_easy_page_set_lan_dns(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'DhcpServerConfiguration', 'page': 'EasySetupPage'}
        node = "DhcpServerConfiguration"
        kwmap = {"manual": "DnsManualEnable", "pridns": "DnsPrimary", "secdns": "DnsSecondary"}
        data = {"DhcpServerConfiguration":{"data":{}}}           
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_easy_page_set_lan_dnsv6(self, **kwargs): #__request_post_test_done
        """   """
        params = {'api': 'Ipv6LanConfig', 'page': 'EasySetupPage'}
        node = "Ipv6LanConfig"
        kwmap = {"manual": "DnsManualEnable", "pridns": "DnsPrimary", "secdns": "DnsSecondary"}
        data = {"Ipv6LanConfig":{"data":[{}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_easy_page_set_wifi_2g(self, **kwargs): #__request_post_test_done
        """   """
        params = {'api': 'LanWlanObject', 'page': 'EasySetupPage-WirelessSetting'}
        node = "LanWlanObject"
        kwmap = {"ssid": "SSID", "authen": "Security", "password": "KeyPassphrase"}
        data = {"LanWlanObject":{"data":[{"Index":1}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_easy_page_set_wifi_band_steering(self, **kwargs): #__request_post_test_done
        """   """
        params = {'api': 'LanWlanObject', 'page': 'EasySetupPage-WirelessSetting'}
        node = "LanWlanObject"
        kwmap = {"enable": "BandSteering"}
        data = {"LanWlanObject":{"data":[{"Index":1}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_easy_page_set_wifi_5g(self, **kwargs): #__request_post_test_done
        """   """
        params = {'api': 'LanWlan11acObject', 'page': 'EasySetupPage-WirelessSetting'}
        node = "LanWlan11acObject"
        kwmap = {"ssid": "SSID", "authen": "Security", "password": "KeyPassphrase"}
        data = {"LanWlan11acObject":{"data":[{"Index":1}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_easy_page_set_ddns(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'DDnsCfg', 'page': 'EasySetupPage'}
        node = "DDnsCfg"
        kwmap = {'enable': 'Enable', 'mode': 'serverMode', 'type': 'serviceType', 'interface': 'Ifname', 
                'provider': 'ProviderName', 'hostname': 'MyHostName', 'username': 'Username', 
                'password': 'Password', 'wildcard': 'Wildcard'}
        data = {"DDnsCfg":{"data":{}}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_easy_page_change_modem_password(self, **kwargs): #__request_post_test_done
        """   """
        params = {'cmd': 'WebAccountSetting', 'page': 'EasySetupPage'}
        node = "WebAccountSetting"
        kwmap = {'username': 'username', 'currentpasswd': 'oldPassword', 'newpasswd': 'newPassword', 'newpasswdconfirm': 'newPasswordConfirm'}
        data = {"WebAccountSetting":{"data":[{}]}}
        ret = self.ont_set_common("/sys/", params, node, kwmap, data, **kwargs)
        if ret:
            self.password = kwargs['newpasswd']
        return ret
                       
    def ont_register_id_set(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs':'RegistrationID', 'page':'NetworkPage-SLID'}
        node = "RegistrationID"
        kwmap = {'regid': 'RegisID'}
        data = {"RegistrationID":{"data":{}}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wan_add_pppoe(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'AdvancedSetupPage-WANConnection'}
        node = "WANPPPConnection"
        kwmap = {'wanidx': 'iid'}
        data = {"WANPPPConnection":{"data":[{}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wan_add_dhcp(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'WANIPConnection', 'page': 'AdvancedSetupPage-WANConnection'}
        node = "WANIPConnection"
        kwmap = {'wanidx': 'iid'}
        data = {"WANIPConnection":{"data":[{"connectionType":"IP_Routed", "addressingType":"Dhcp","VLANMode":"UNTAG"}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wan_add_static(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'WANIPConnection', 'page': 'AdvancedSetupPage-WANConnection'}
        node = "WANIPConnection"
        kwmap = {'wanidx': 'iid'}
        data = {"WANIPConnection":{"data":[{"connectionType":"IP_Routed", "addressingType":"Static","VLANMode":"UNTAG"}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wan_add_bridge(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'WANIPConnection', 'page': 'AdvancedSetupPage-WANConnection'}
        node = "WANIPConnection"
        kwmap = {'wanidx': 'iid'}
        data = {"WANIPConnection":{"data":[{"connectionType":"IP_Bridged", "VLANMode":"UNTAG"}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wan_remove(self, **kwargs): #__request_delete_test_done
        """   """
        params = {'objs': 'WANObject', 'page': 'AdvancedSetupPage-WANConnection'}
        data = {"WANObject":{"data":[{"iid":kwargs['wanidx'], "Active":False}]}}
        rsp = self.__request_delete("/tr98/", params, data)
        print (rsp)
        if rsp['WANObject']['status_code'] == 200 and 'error' not in rsp['WANObject']:
            print ("Setting configuration successfully!")
            return True
        else:
            print ("Oops...Something went wrong, setting configuration failed!")
            return False

    def ont_wan_get_current_mode(self, **kwargs): #__request_delete_test_done
        """   """
        tmpparams = {'objs': 'WANObject', 'page': 'AdvancedSetupPage-WANConnection'}
        cur_wan_list = self.__request_get("/tr98/", tmpparams)['WANObject']['data']
        for elem in cur_wan_list:
            if elem['iid'] == kwargs['wanidx']:
                cur_wan = elem['ConnectionType']
        #print('The current WAN mode is {}'.format(cur_wan)) 
        return cur_wan   

    def ont_wan_get_current_node(self, **kwargs): #__request_delete_test_done
        """   """
        tmpparams = {'objs': 'WANObject', 'page': 'AdvancedSetupPage-WANConnection'}
        cur_wan_list = self.__request_get("/tr98/", tmpparams)['WANObject']['data']
        for elem in cur_wan_list:
            if elem['iid'] == kwargs['wanidx']:
                cur_wan = elem['ConnectionType']
        #print('The current WAN mode is {}'.format(cur_wan))
        if cur_wan=='PPPoE':
            node="WANPPPConnection"
        else:
            node="WANIPConnection"        
        return node

    def ont_wan_set_default_route(self, **kwargs): #__request_post_test_done
        """   """
        node=self.ont_wan_get_current_node(wanidx=kwargs['wanidx'])
        params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
        kwmap = {'wanidx': 'iid'}
        data = {node:{"data":[{"ServiceList":"INTERNET"}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_wan_unset_default_route(self, **kwargs): #__request_post_test_done
        """   """
        node=self.ont_wan_get_current_node(wanidx=kwargs['wanidx'])
        params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
        kwmap = {'wanidx': 'iid'}
        data = {node:{"data":[{"ServiceList":""}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_wan_set_status(self, **kwargs): #__request_post_test_done
        """   """
        node=self.ont_wan_get_current_node(wanidx=kwargs['wanidx'])
        params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
        kwmap = {'wanidx': 'iid', 'enable': 'enable'}
        data = {node:{"data":[{}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wan_set_ip_version(self, **kwargs): #__request_post_test_done
        """ IPv4/IPv6 | IPv4 | IPv6  """
        node=self.ont_wan_get_current_node(wanidx=kwargs['wanidx'])
        params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
        kwmap = {'wanidx': 'iid', "mode":"Ipversion"}
        data = {node:{"data":[{}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wan_set_dns(self, **kwargs): #__request_post_test_done
        """   """
        cur_wan = self.ont_wan_get_current_mode(kwargs['wanidx'])
        if cur_wan !='Bridge':
            if cur_wan=='PPPoE':
                node="WANPPPConnection"
            else:
                node="WANIPConnection"
            cur_ipmode=self.__request_get("/tr98/", params)[node]['data'][0]['Ipversion']
            if cur_ipmode == 'IPv6':
                print("Current WAN IP mode does enable IPv4, do not set...")
                return False
            else:
                params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
                kwmap = {'wanidx': 'iid', "dnsmanual":"DNSEnabled", 'dnsservers': 'DNSServers'}
                data = {node:{"data":[{}]}}
                return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
        else:
            print("Current WAN is not a Routed WAN, cannot set DNS!")
            return False
            
    def ont_wan_set_nat(self, **kwargs): #__request_post_test_done
        """   """
        node=self.ont_wan_get_current_node(wanidx=kwargs['wanidx'])
        params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
        kwmap = {'wanidx': 'iid', 'natenable': 'NATEnabled'}
        data = {node:{"data":[{}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
                       
    def ont_wan_set_8021q_mode(self, **kwargs): #__request_post_test_done
        """ UNTAG | TAG | TRANSPARENT """
        node=self.ont_wan_get_current_node(wanidx=kwargs['wanidx'])
        params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
        kwmap = {'wanidx': 'iid', 'mode': 'VLANMode', 'vlanid': 'VLANId', 'cos': 'COS'}
        data = {node:{"data":[{}]}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wan_set_passthrough(self, **kwargs): #__request_post_test_done
        """   """
        cur_wan = self.ont_wan_get_current_mode(wanidx=kwargs['wanidx'])
        if cur_wan=="Bridge":
            node="WANIPConnection"
            params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
            kwmap = {'wanidx': 'iid', 'startvid': 'START_VID', 'endvid': 'END_VID', 'ignore_tag': 'IGNORE_TAG', 'allow_untag': 'ALLOW_UNTAG'}
            data = {node:{"data":[{"VLANMode":"PASSTHROUGH"}]}}
            return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
        else:
            print("Current WAN is not bridge, cannot set passthrough mode!")
            return False
            
    def ont_wan_set_ipv6_mode(self, **kwargs): #__request_post_test_done
        """ slaac | dhcp6  """
        cur_wan = self.ont_wan_get_current_mode(wanidx=kwargs['wanidx'])
        if cur_wan=="PPPoE" or cur_wan=='Dynamic':
            if cur_wan=='PPPoE':
                node="WANPPPConnection"
            else:
                node="WANIPConnection"
            params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
            cur_ipmode=self.__request_get("/tr98/", params)[node]['data'][0]['Ipversion']
            if cur_ipmode == 'IPv4':
                print("Current WAN IP mode does enable IPv6, do not set...")
                return False
            else:
                kwmap = {'wanidx': 'iid', 'ip6mode':'ip6Mode', 'pdenable': 'ip6PdEnable'}
                data = {node:{"data":[{}]}}
                return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
        else:
            print("Current WAN is not a PPPoE or DHCP WAN, cannot set DNS mode!")
            return False

    def ont_wan_set_dnsv6(self, **kwargs): #__request_post_test_done
        """ auto | manual  """
        cur_wan = self.ont_wan_get_current_mode(wanidx=kwargs['wanidx'])
        if cur_wan !='Bridge':
            if cur_wan=='PPPoE':
                node="WANPPPConnection"
            else:
                node="WANIPConnection"
            params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
            cur_ipmode=self.__request_get("/tr98/", params)[node]['data'][0]['Ipversion']
            if cur_ipmode == 'IPv4':
                print("Current WAN IP mode does enable IPv6, do not set...")
                return False
            else:
                kwmap = {'wanidx': 'iid', 'mode':'ip6DnsMode', 'pridns': 'ip6DnsPriServer', 'secdns':'ip6DnsSecServer'}
                data = {node:{"data":[{}]}}
                return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
        else:
            print("Current WAN is not a Routed WAN, cannot set DNS!")
            return False

    def ont_wan_set_igmp(self, **kwargs): #__request_post_test_done
        """ proxy proxyql True | False  """
        cur_wan = self.ont_wan_get_current_mode(wanidx=kwargs['wanidx'])
        if cur_wan !='Bridge':
            if cur_wan=='PPPoE':
                node="WANPPPConnection"
            else:
                node="WANIPConnection"
            params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
            cur_ipmode=self.__request_get("/tr98/", params)[node]['data'][0]['Ipversion']
            if cur_ipmode == 'IPv6':
                print("Current WAN IP mode does enable IPv4, do not set...")
                return False
            else:
                kwmap = {'wanidx': 'iid', 'proxy':'igmpproxyEna', 'proxyql': 'igmpproxyQLEna'}
                data = {node:{"data":[{}]}}
                return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
        else:
            print("Current WAN is not a Routed WAN, cannot set DNS!")
            return False        

    def ont_wan_pppoe_set_account(self, **kwargs): #__request_post_test_done
        """   """
        cur_wan = self.ont_wan_get_current_mode(wanidx=kwargs['wanidx'])
        if cur_wan=="PPPoE":
            node="WANPPPConnection"
            params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
            kwmap = {'wanidx': 'iid', 'username':'username', 'password': 'password'}
            data = {node:{"data":[{}]}}
            return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
        else:
            print("Current WAN is not a PPPoE WAN, cannot set PPPoE account!")
            return False
            
    def ont_wan_pppoe_set_connection_mode(self, **kwargs): #__request_post_test_done
        """ Connect_Keep_Alive |  Connect_on_Demand | Connect_Manually """
        """ PPPoEManualState: DisConnect | Connect """
        cur_wan = self.ont_wan_get_current_mode(wanidx=kwargs['wanidx'])
        if cur_wan=="PPPoE":
            node="WANPPPConnection"
            params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
            kwmap = {'wanidx': 'iid', 'mode': 'PPPoEConnectionType', 'lcpecho':'PPPLCPEcho', 'lcpretry':'PPPLCPEchoRetry', 'idle':'IdleTime', 'manual': 'PPPoEManualState'}
            data = {node:{"data":[{}]}}
            return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
        else:
            print("Current WAN is not a PPPoE WAN, cannot set PPPoE account!")
            return False
                       
    def ont_wan_static_set_ipv4(self, **kwargs): #__request_post_test_done
        """   """
        cur_wan = self.ont_wan_get_current_mode(wanidx=kwargs['wanidx'])
        if cur_wan=="Static":
            node="WANIPConnection"
            params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
            cur_ipmode=self.__request_get("/tr98/", params)[node]['data'][0]['Ipversion']
            if cur_ipmode=='IPv6':
                print("Current WAN is not configured IPv4, do not set")
                return False
            else:
                kwmap = {'wanidx': 'iid', 'ip':'externalIPAddress', 'mask': 'subnetMask', 'gateway': 'defaultGateway', 'dnsservers':'DNSServers'}
                data = {node:{"data":[{}]}}
                return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
        else:
            print("Current WAN is not a Static WAN, cannot set IP address")
            return False
            
    def ont_wan_static_set_ipv6(self, **kwargs): #__request_post_test_done
        """   """
        cur_wan = self.ont_wan_get_current_mode(wanidx=kwargs['wanidx'])
        if cur_wan=="Static":
            node="WANIPConnection"
            params = {'objs': node, 'page': 'AdvancedSetupPage-WANConnection'}
            cur_ipmode=self.__request_get("/tr98/", params)[node]['data'][0]['Ipversion']
            if cur_ipmode=='IPv6':
                print("Current WAN is not configured IPv6, do not set")
                return False
            else:
                kwmap = {'wanidx': 'iid', 'ip6':'ip6AddrGlobal', 'prefix': 'ip6PrefixLen', 'gateway': 'ip6ManualGwAddr', 'pridns':'ip6DnsPriServer', 'secdns':'ip6DnsSecServer'}
                data = {node:{"data":[{}]}}
                return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
        else:
            print("Current WAN is not a Static WAN, cannot set IP address")
            return False
                        
    def ont_lan_set_ethernet_port_speed_mode(self, **kwargs): #__request_post_test_done
        """ Full/100, Half/100, Full/10, Half/10, Full/1000 Auto/Auto """
        params = {'objs': 'LANPortConfig', 'page': 'NetworkPage-Lan'}
        node="LANPortConfig"
        data = {"LANPortConfig":{"data":[{}]}}
        kwmap={'lanidx':'iid', 'mode': 'Mode'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
                     
    def ont_lan_set_dhcp_server(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'DhcpServerConfiguration', 'page': 'NetworkPage-Lan'}
        data = {"DhcpServerConfiguration":{"data":{}}}
        node="DhcpServerConfiguration"
        kwmap={'enable':'DHCPServerEnable', 'minaddr': 'MinAddress', 'maxaddr':'MaxAddress', 
                'lease': 'DHCPLeaseTime', 'gateway': 'DefaultGateway', 'mask': 'SubnetMask',
                'dnsmanual': 'DnsManualEnable', 'pridns':'DnsPrimary', 'secdns': 'DnsSecondary', 
                'dnsproxyenable': 'DnsProxyEnable'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_lan_add_static_dhcp(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'DHCPStaticLease', 'page': 'NetworkPage-Lan'}
        data = {"DHCPStaticLease":{"data":[{}]}}
        node="DHCPStaticLease"
        kwmap={'idx': 'Index', 'ip': 'IP', 'mac':"MAC"}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_lan_remove_static_dhcp(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'DHCPStaticLease', 'page': 'NetworkPage-Lan'}
        data = {"DHCPStaticLease":{"data":[{"Index": kwargs['idx']}]}}
        rsp = self.__request_delete("/tr98/", params, data)
        print (rsp)
        if rsp['DHCPStaticLease']['status_code'] == 200 and 'error' not in rsp['DHCPStaticLease']:
            print ("Setting configuration successfully!")
            return True
        else:
            print ("Oops...Something went wrong, setting configuration failed!")
            return False
            
    def ont_lan_set_ipv6(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'Ipv6LanConfig', 'page': 'NetworkPage-Lan'}
        data = {"Ipv6LanConfig":{"data":[{}]}}
        node="Ipv6LanConfig"
        kwmap={'enable':'enable', 'mode':'mode', 'pdenable': 'PDEnable', 'prefix': 'prefix', 'lease': 'lease',
                'lladdr': 'br0LinklocalAddr', 'gladdr': 'br0GlobalAddr', 'dnsproxy': 'DnsProxyEnable',
                'dnsmanual':'DnsManualEnable', 'pridns': 'DnsPrimary', 'secdns': 'DnsSecondary',
                'ula':'ULAEnable', 'ulaprefix': 'ULAPrefix', 'ulaprefixlen': 'ULAPrefixLen'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_ddns_set_config(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'DDnsCfg', 'page': 'NetworkPage-DynamicDns'}
        node = "DDnsCfg"
        kwmap = {'enable': 'Enable', 'mode': 'serverMode', 'type': 'serviceType', 'interface': 'Ifname', 
                'provider': 'ProviderName', 'hostname': 'MyHostName', 'username': 'Username', 
                'password': 'Password', 'wildcard': 'Wildcard'}
        data = {"DDnsCfg":{"data":{}}}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_static_route_set_entry(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'StaticRoutingObject', 'page': 'NetworkPage-StaticRouting'}
        data = {"StaticRoutingObject":{"data":[{}]}}
        node="StaticRoutingObject"
        kwmap={'idx':'iid', 'dstip':'DestIp', 'mask':'Netmask', 'gw': 'Gateway', 'interface': 'Interface', 'metric':'Metric', 'active':'Activated'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_static_route_ipv6_set_entry(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'StaticRoutingIpv6Object', 'page': 'NetworkPage-StaticRouting'}
        data = {"StaticRoutingIpv6Object":{"data":[{}]}}
        node='StaticRoutingIpv6Object'
        kwmap={'idx':'iid', 'dstip':'dstIp', 'prefix':'prefixLen', 'gw': 'gateway', 'interface': 'intfName', 'active':'activated'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_static_route_remove_entry(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'StaticRoutingObject', 'page': 'NetworkPage-StaticRouting'}
        data = {"StaticRoutingObject":{"data":[{'iid': kwargs['idx']}]}}
        rsp = self.__request_delete("/tr98/", params, data)
        print (rsp)
        if rsp['StaticRoutingObject']['status_code'] == 200 and 'error' not in rsp['StaticRoutingObject']:
            print ("Setting configuration successfully!")
            return True
        else:
            print ("Oops...Something went wrong, setting configuration failed!")
            return False

    def ont_static_route_ipv6_remove_entry(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'StaticRoutingIpv6Object', 'page': 'NetworkPage-StaticRouting'}
        data = {"StaticRoutingIpv6Object":{"data":[{'iid': kwargs['idx']}]}}
        rsp = self.__request_delete("/tr98/", params, data)
        print (rsp)
        if rsp['StaticRoutingIpv6Object']['status_code'] == 200 and 'error' not in rsp['StaticRoutingIpv6Object']:
            print ("Setting configuration successfully!")
            return True
        else:
            print ("Oops...Something went wrong, setting configuration failed!")
            return False

    def ont_arp_setting_timeout(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'ARPSetting', 'page': 'NetworkPage-Arp'}
        data = {"ARPSetting":{"data":{}}}
        kwmap={'timeout': 'timeout'}
        node="ARPSetting"
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_firewall_set_spi_firewall(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'FireWallCfg', 'page': 'SecurityPage-FirewallDos'}
        data = {"FireWallCfg":{"data":{}}}
        node="FireWallCfg"
        kwmap={'spi':'spi_status', 'spiv6':'spi6_status'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_dmz_set(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'DmzHostConfig', 'page': 'FirewallSetupPage-Dmz'}
        data = {"DmzHostConfig":{"data":[{}]}}
        node="DmzHostConfig"
        kwmap={'enable': 'enable', 'interface': 'intfName','ipaddr': 'IPAddress'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_portforwarding_set_entry(self, **kwargs): #__request_post_test_done
        """   """
        objs='PortForwarding.'+ str(kwargs['wanidx'])
        params = {'objs': objs, 'page': 'FirewallSetupPage-PortForwarding'}
        data = {"PortForwarding":{"data":[{}]}}
        node="PortForwarding"
        kwmap={'startport': 'StartPort', 'endport': 'EndPort',
               'localsport': 'LocalSPort', 'localeport': 'LocalEPort', 
               'proto': 'Protocol', 'ip': 'LocalIP', 'idx': 'eid',
               'wanidx': 'iid', 'active': 'active'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_portforwarding_remove_entry(self, **kwargs): #__request_post_test_done
        """   """
        objs='PortForwarding.'+ str(kwargs['wanidx'])
        params = {'objs': objs, 'page': 'FirewallSetupPage-PortForwarding'}
        data = {"PortForwarding":{"data":[{'iid':kwargs['wanidx'], 'eid': kwargs['idx']}]}}
        rsp = self.__request_delete("/tr98/", params, data)
        print (rsp)
        if rsp['PortForwarding']['status_code'] == 200 and 'error' not in rsp['PortForwarding']:
            print ("Setting configuration successfully!")
            return True
        else:
            print ("Oops...Something went wrong, setting configuration failed!")
            return False
            
    def ont_alg_switch(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'AlgSwitchCfg', 'page': 'NatForwardingPage-AlgSwitch'}
        data = {"AlgSwitchCfg":{"data":{}}}
        node="AlgSwitchCfg"
        kwmap={"ftp": "ftp","sip": "sip","h323": "h323","rtsp": "rtsp","l2tp": "l2tp","ipsec": "ipsec","pptp": "pptp","tftp": "tftp"}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_port_mapping_set_active(self, **kwargs): #__implement_later
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_port_mapping_set_group(self, **kwargs): #__implement_later
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_port_mapping_remove_group(self, **kwargs): #__implement_later
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_upnp_setting(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'UPnPCfg', 'page': 'NatForwardingPage-Upnp'}
        data = {"UPnPCfg":{"data":{}}}
        node="UPnPCfg"
        kwmap={'autoconf':'autoconf','enable':'enable'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_l2_filter_set_common(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'L2FilterCommon', 'page': 'FilterPage-L2Filter'}
        data = {"L2FilterCommon":{"data":{"MapEnable": True}}}
        node='L2FilterCommon'
        kwmap={'type': 'TableType', 'enable': 'Active'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_l2_filter_set_entry(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'L2FilterCfg', 'page': 'FilterPage-L2Filter'}
        data = {"L2FilterCfg":{"data":[{}]}}
        node="L2FilterCfg"
        kwmap={'srcmac': 'SrcMac', 'dstmac':'DestMac', 'enable': 'Active', 'idx': 'Index'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_l2_filter_remove_entry(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'L2FilterCfg', 'page': 'FilterPage-L2Filter'}
        data = {"L2FilterCfg":{"data":[{"Index":kwargs['idx']}]}}
        rsp = self.__request_delete("/tr98/", params, data)
        print (rsp)
        if rsp['L2FilterCfg']['status_code'] == 200 and 'error' not in rsp['L2FilterCfg']:
            print ("Setting configuration successfully!")
            return True
        else:
            print ("Oops...Something went wrong, setting configuration failed!")
            return False

    def ont_url_filter_set_common(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'URLCommon', 'page': 'FilterPage-UrlFilter'}
        data = {"URLCommon":{"data":[{}]}}
        node="URLCommon"
        kwmap={'enable': 'URLCommon'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_url_filter_set_entry(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'URLFilterObject', 'page': 'FilterPage-UrlFilter'}
        data = {"URLFilterObject":{"data":[{}]}}
        node="URLFilterObject"
        kwmap={'Url': 'URL', 'enable': 'Activate', 'idx': 'Index'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    def ont_url_filter_remove_entry(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'URLFilterObject', 'page': 'FilterPage-UrlFilter'}
        data = {"URLFilterObject":{"data":[{"Index":kwargs['idx']}]}}
        rsp = self.__request_delete("/tr98/", params, data)
        print (rsp)
        if rsp['URLFilterObject']['status_code'] == 200 and 'error' not in rsp['URLFilterObject']:
            print ("Setting configuration successfully!")
            return True
        else:
            print ("Oops...Something went wrong, setting configuration failed!")
            return False

    def ont_l3_filter_set_common(self, **kwargs): #__request_post_test_done
        """ Black | White  """
        params = {'objs': 'L3FilterCommon', 'page': 'FilterPage-L3Filter'}
        data = {"L3FilterCommon":{"data":{"MapEnable": True}}}
        node="L3FilterCommon"
        kwmap={'type': 'TableType', 'enable': 'Active', }
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
                       
    def ont_l3_filter_set_entry(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'L3FilterConfig', 'page': 'FilterPage-L3Filter'}
        data = {"L3FilterConfig":{"data":[{}]}}
        node= "L3FilterConfig"
        kwmap={'idx': 'iid', 'enable': 'Active', 'srcip': 'SrcIP', 'dstip': 'DestIP', 
                'srcportfrom': 'SrcPortFrom', 'dstportfrom': 'DestPortFrom', 
                'srcportto': 'SrcPortTo', 'dstportto': 'DestPortTo',
                'srcmask': 'SrcMask', 'dstmask': 'DestMask', 'proto': 'Protocol'}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_l3_filter_remove_entry(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'L3FilterConfig', 'page': 'FilterPage-L3Filter'}
        data = {"L3FilterConfig":{"data":[{"iid":kwargs['idx']}]}}
        rsp = self.__request_delete("/tr98/", params, data)
        print (rsp)
        if rsp['L3FilterConfig']['status_code'] == 200 and 'error' not in rsp['L3FilterConfig']:
            print ("Setting configuration successfully!")
            return True
        else:
            print ("Oops...Something went wrong, setting configuration failed!")
            return False
            
    def ont_wifi_2g_set_radio(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wifi_2g_set_country_code(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wifi_2g_set_channel_mode(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wifi_2g_set_channel_list(self, **kwargs):
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wifi_2g_set_ssid(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wifi_2g_set_wpa(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wifi_2g_set_mac_filter_enable(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wifi_2g_set_mac_filter_mode(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wifi_2g_set_mac_filter_entry(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_wifi_refresh_setting(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_administrator_change_password(self, **kwargs): #__request_post_test_done
        """   """
        params = {'cmd': 'WebAccountSetting', 'page': 'ChangePasswordPage'}
        node = "WebAccountSetting"
        kwmap = {'username': 'username', 'currentpasswd': 'oldPassword', 'newpasswd': 'newPassword', 'newpasswdconfirm': 'newPasswordConfirm'}
        data = {"WebAccountSetting":{"data":[{}]}}
        ret = self.ont_set_common("/sys/", params, node, kwmap, data, **kwargs)
        if ret:
            self.password = kwargs['newpasswd']
        return ret
            
    def ont_administrator_set_login_permission_on_interface(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)
            
    def ont_web_session_timeout(self, **kwargs): #__request_post_test_done
        """   """
        params = {'objs': 'Administration'}
        data = {"Administration":{"data":{}}}
        kwmap={'timeout': 'timeout'}
        node='Administration'
        return self.ont_set_common("/sys/", params, node, kwmap, data, **kwargs)
            
    def ont_ntp_set_active(self, **kwargs): 
        """   """
        params = {'objs': 'WANPPPConnection', 'page': 'EasySetupPage'}
        node = ""
        kwmap = {}
        data = {}
        return self.ont_set_common("/tr98/", params, node, kwmap, data, **kwargs)

    # June-2025 added for the reboot and restore functions
    def reboot_device(self):
        """
        reboot ont from web
        """
        node = "Reboot"
        page = 'MaintainancePage-Reboot'
        params = {'objs': node, 'page': page}
        kwmap = {'rebootReason': 'rebootReason'}
        data = {node: {"data": {'rebootReason': 'reboot'}}}
        self.ont_set_common("/sys/", params, node, kwmap, data)

    def restore_factory_default(self):
        """
        restore ont from web
        """
        node = "RestoreFactory"
        page = 'MaintainancePage-RestoreDefault'
        params = {'objs': node, 'page': page}
        kwmap = {'restoreType': 'restoreType'}
        data = {node: {"data": {'restoreType': 'Full'}}}
        self.ont_set_common("/sys/", params, node, kwmap, data)

    # June-2025 added for the firmware upgrade
    def ont_pre_upgrade_firmware(self, **kwargs):
        """
        Pre upgrade the firmware of the device.
        """
        params = {'api': 'PreUpgrade', 'page': 'MaintainancePage-FirmwareUpgrade'}
        node = "PreUpgrade"
        kwmap = {'filename': 'FileName'}
        data = {node:{"data":[{'iid': 1, "Type": "firmware"}]}}
        return self.ont_set_common("/sys/", params, node, kwmap, data, **kwargs)

    def ont_upgrade_firmware(self, **kwargs):
        """
        Upgrade the firmware of the device.
        """
        params = {'objs': 'FirmwareUpgrade', 'page': 'MaintainancePage-FirmwareUpgrade'}
        files = {'file' : (kwargs['filename'], open(kwargs['filepath'], 'rb'), 'application/octet-stream')}
        tmpcsrf = self.__request_get_token("/sys/", params)
        print("Uploading firmware and writing to device...")
        return self.__request_post("/bin/", params, files=files, manualcsrf=tmpcsrf, **kwargs)

    # Added custom functions for CDRT
    def cdrt_add_port_forwarding_tcp_rules(self, **kwargs):
        """ custom TCP port forwarding rules for CDRT """
        if 'wanIndex' not in kwargs:
            print("wanIndex is not specified, using default value 1")
            return self.ont_portforwarding_set_entry(wanidx=1, idx=kwargs['index'], active=True,
                                                     startport=kwargs['virtualTcpServicePort'+str(kwargs['cdrtidx'])],
                                                     endport=kwargs['virtualTcpServicePort'+str(kwargs['cdrtidx'])], 
                                                     localsport=kwargs['virtualTcpServiceLanPort'+str(kwargs['cdrtidx'])],
                                                     localeport=kwargs['virtualTcpServiceLanPort'+str(kwargs['cdrtidx'])], 
                                                     ip=kwargs['virtualTcpServiceHost'+str(kwargs['cdrtidx'])], proto='TCP')
        else:
            # print(f"wanIndex is specified as {kwargs['wanIndex']}, using it to set port forwarding rules")
            return self.ont_portforwarding_set_entry(wanidx=kwargs['wanIndex'], idx=kwargs['index'], active=True,
                                                     startport=kwargs['virtualTcpServicePort'+str(kwargs['cdrtidx'])],
                                                     endport=kwargs['virtualTcpServicePort'+str(kwargs['cdrtidx'])], 
                                                     localsport=kwargs['virtualTcpServiceLanPort'+str(kwargs['cdrtidx'])],
                                                     localeport=kwargs['virtualTcpServiceLanPort'+str(kwargs['cdrtidx'])], 
                                                     ip=kwargs['virtualTcpServiceHost'+str(kwargs['cdrtidx'])], proto='TCP')

    def cdrt_add_port_forwarding_udp_rules(self, **kwargs):
        """ custom UDP port forwarding rules for CDRT """
        if 'wanIndex' not in kwargs:
            print("wanIndex is not specified, using default value 1")
            return self.ont_portforwarding_set_entry(wanidx=1, idx=kwargs['index'], active=True,
                                                     startport=kwargs['virtualUdpServicePort'+str(kwargs['cdrtidx'])],
                                                     endport=kwargs['virtualUdpServicePort'+str(kwargs['cdrtidx'])], 
                                                     localsport=kwargs['virtualUdpServiceLanPort'+str(kwargs['cdrtidx'])],
                                                     localeport=kwargs['virtualUdpServiceLanPort'+str(kwargs['cdrtidx'])], 
                                                     ip=kwargs['virtualUdpServiceHost'+str(kwargs['cdrtidx'])], proto='UDP')
        else:
            # print(f"wanIndex is specified as {kwargs['wanIndex']}, using it to set port forwarding rules")
            return self.ont_portforwarding_set_entry(wanidx=kwargs['wanIndex'], idx=kwargs['index'], active=True,
                                                     startport=kwargs['virtualUdpServicePort'+str(kwargs['cdrtidx'])],
                                                     endport=kwargs['virtualUdpServicePort'+str(kwargs['cdrtidx'])], 
                                                     localsport=kwargs['virtualUdpServiceLanPort'+str(kwargs['cdrtidx'])],
                                                     localeport=kwargs['virtualUdpServiceLanPort'+str(kwargs['cdrtidx'])], 
                                                     ip=kwargs['virtualUdpServiceHost'+str(kwargs['cdrtidx'])], proto='UDP')

    def cdrt_add_dhcp_reservation_entries(self, **kwargs):
        """ custom DHCP reservation list for CDRT """
        return self.ont_lan_add_static_dhcp(idx=kwargs['index'], ip=kwargs['dhcpClientReservedIp'+str(kwargs['index'])], 
                                            mac=kwargs['dhcpClientReservedMac'+str(kwargs['index'])])
        

    def cdrt_modify_dhcp_server_config(self, **kwargs):
        """ custom DHCP server config for CDRT """
        return self.ont_lan_set_dhcp_server(lease=kwargs['dhcpClientLeaseTime'], minaddr=kwargs['dhcpClientStart'], 
                                            maxaddr=kwargs['dhcpClientEnd'])
    
    def cdrt_set_dmz(self, **kwargs):
        """ custom DMZ setting for CDRT """
        return self.ont_dmz_set(enable=True, interface='WAN'+str(kwargs['wanIndex']), ipaddr=kwargs['lanDmzHost'])

    # Function to get the firmware version
    def get_firmware_version(self):
        return self.ont_get_device_info()['softwareVersion']
    
    def cdrt_change_wan_mode_to_dhcp(self, **kwargs):
        """ custom WAN mode change to DHCP for CDRT """
        self.ont_wan_set_status(wanidx=kwargs['wanIndex'], enable=False)
        time.sleep(5)
        self.ont_wan_unset_default_route(wanidx=kwargs['wanIndex'])
        time.sleep(5)
        self.ont_wan_remove(wanidx=kwargs['wanIndex'])
        time.sleep(5)
        print(f"Changing WAN{kwargs['wanIndex']} mode to DHCP...")
        self.ont_wan_add_dhcp(wanidx=kwargs['wanIndex'])
        time.sleep(5)
        self.ont_wan_set_default_route(wanidx=kwargs['wanIndex'])
        if kwargs['vlanMode'] == 'UNTAG':
            self.ont_wan_set_8021q_mode(wanidx=kwargs['wanIndex'], mode=kwargs['vlanMode'])
        elif kwargs['vlanMode'] == 'TAG':
            self.ont_wan_set_8021q_mode(wanidx=kwargs['wanIndex'], mode=kwargs['vlanMode'], 
                                        vlanid=kwargs['vlanId'], cos=kwargs['vlanCoS'])
        else:
            print(f"Invalid VLAN mode: {kwargs['vlanMode']}, cannot set 802.1Q mode")
            return False
        return self.ont_wan_set_status(wanidx=kwargs['wanIndex'], enable=True)

def main():
    pass
    #a = OneWeb(ip='10.72.203.99',user="root", passwd="Root@Kvblcpe", http_port=42209)
    # a = OneWeb(ip='192.168.220.1',user="root", passwd="Root@Kvblcpe", ssl=True)
    #print (a.ont_get_device_info())
    #fwname='G_ONU_N_Dewberry_2.12-0083.07.encrypted.signed.x'
    #fwname='G_ONU_N_Dewberry_2.12-0084.08_based_2.12-0083.08.encrypted.signed.x'
    #fwpath='D:\\cdrouter-jenkins\\firmware\\G_ONU_N_Dewberry_2.12-0083.07.encrypted.signed.x'
    #a.ont_pre_upgrade_firmware(filename=fwname)
    #time.sleep(2)
    #a.ont_upgrade_firmware(filename=fwname, filepath=fwpath)
    #a.ont_get_device_info()
    # a.ont_set_wifi_2G_easy_setup(ssid2g="HAIPL",pwd2g="12345678")
    # a.ont_set_lan_easy_setup(lease_time="abc")
    # a.ont_easy_page_set_pppoe_account(username="hailephan1", password="123456")
    # a.ont_easy_page_set_pppoe_account(username="hailephan2")
    # a.ont_easy_page_set_pppoe_account(password="123456aaaaa")
    # a.ont_easy_page_set_lan_dhcp_server(enable=False)
    # a.ont_easy_page_set_lan_dhcp_server(enable=True)
    # a.ont_easy_page_set_lan_dhcp_server(leasetime=2222)
    # a.ont_easy_page_set_lan_dns(manual=True,pridns="1.1.1.1",secdns="8.8.8.8")
    # a.ont_easy_page_set_lan_dns(manual=False)
    # a.ont_easy_page_set_lan_dnsv6(manual=True, pridns="2001::1", secdns="2002::1")
    # a.ont_easy_page_set_lan_dnsv6(manual=False)
    # a.ont_easy_page_set_wifi_2g(ssid="phanlehai",authen='None')
    # a.ont_easy_page_set_wifi_2g(ssid='haipl',authen='Wpa2Psk',password='1234567800')
    # a.ont_easy_page_set_wifi_band_steering(enable=False)
    # a.ont_easy_page_set_wifi_band_steering(enable=True)
    # a.ont_easy_page_set_wifi_band_steering(enable=False)
    # time.sleep(15)
    # a.ont_easy_page_set_wifi_5g(ssid="phanlehai5G",authen='None')
    # a.ont_easy_page_set_wifi_5g(ssid='haipl5G',authen='Wpa2Psk',password='1234567800')
    # a.ont_easy_page_set_ddns(enable=True, mode='auto', provider='www.dyn.com', hostname="testdzs.dyn.com", username='admin1', password='12345678')
    # a.ont_easy_page_set_ddns(enable=False)
    # a.ont_easy_page_set_modem_password(username='admin', currentpasswd='1', newpasswd='2', newpasswdconfirm='3')
    # a.ont_easy_page_set_modem_password(username='admin', currentpasswd='2', newpasswd='3', newpasswdconfirm='3')
    # a.ont_easy_page_set_modem_password(username='admin', currentpasswd='2', newpasswd='1', newpasswdconfirm='1')
    # a.ont_register_id_set(regid='1234567890a')
    #a.ont_wan_remove(wanidx=0)
    # print('adding a new wan interface...')
    # a.ont_wan_add_pppoe(wanidx=0)
    # print('wait for 10 seconds...')
    # time.sleep(10)
    # a.ont_wan_add_dhcp(wanidx=4)
    # a.ont_wan_add_static(wanidx=2)
    # a.ont_wan_add_bridge(wanidx=4)
    # a.ont_wan_unset_default_route(wanidx=1)
    # a.ont_wan_set_default_route(wanidx=0)
    # print('setting wan status to be enabled')
    # a.ont_wan_set_status(wanidx=0, enable=True)
    # a.ont_wan_set_status(wanidx=1, enable=False)
    # a.ont_wan_set_ip_version(wanidx=0, mode="IPv4/IPv6")
    # a.ont_wan_set_ip_version(wanidx=1, mode="IPv6")
    # a.ont_wan_set_ip_version(wanidx=2, mode="IPv4/IPv6")
    # a.ont_wan_set_dns(wanidx=0, dnsmanual=True, dnsservers='1.1.1.1,8.8.8.8')
    # a.ont_wan_set_dns(wanidx=0, dnsmanual=False)
    # a.ont_wan_set_nat(wanidx=0, natenable=True)
    # a.ont_wan_set_nat(wanidx=2, natenable=False)
    # a.ont_wan_set_8021q_mode(wanidx=0, mode='TAG', vlanid=77, cos=0)
    # a.ont_wan_set_8021q_mode(wanidx=1, mode='TAG', vlanid=103, cos=3)
    # a.ont_wan_set_8021q_mode(wanidx=0, mode='UNTAG')
    # a.ont_wan_set_8021q_mode(wanidx=1, mode='UNTAG')   
    # a.ont_wan_set_passthrough(wanidx=3, startvid=12, endvid=102, ignore_tag=1, allow_untag=0)
    # a.ont_wan_set_passthrough(wanidx=0)
    # a.ont_wan_set_dnsv6(wanidx=0, mode='manual', pridns='2002::1:1', secdns='2002::2:1')
    # a.ont_wan_set_dnsv6(wanidx=1, mode='manual', pridns='2001::1:1', secdns='2002::2:1')
    # a.ont_wan_set_dnsv6(wanidx=2, mode='manual', pridns='2001::1', secdns='2002::1')
    # a.ont_wan_set_dnsv6(wanidx=3, mode='manual', pridns='2001::1', secdns='2002::1')
    # a.ont_wan_set_dnsv6(wanidx=0, mode='auto')
    # a.ont_wan_set_dnsv6(wanidx=1, mode='auto')
    # a.ont_wan_set_dnsv6(wanidx=2, mode='auto')
    # a.ont_wan_set_dnsv6(wanidx=3, mode='auto')
    # a. ont_wan_set_ipv6_mode(wanidx=0, ip6mode='dhcp6', pdenable=True)
    # a. ont_wan_set_ipv6_mode(wanidx=1, ip6mode='dhcp6', pdenable=True)
    # a. ont_wan_set_ipv6_mode(wanidx=2, ip6mode='dhcp6', pdenable=True)
    # a. ont_wan_set_ipv6_mode(wanidx=3, ip6mode='dhcp6', pdenable=True)
    # a.ont_wan_pppoe_set_account(wanidx=0, username='phanlehai', password='haiphanle')
    # a.ont_wan_pppoe_set_account(wanidx=1, username='phanlehai', password='haiphanle')
    # a.ont_wan_pppoe_set_account(wanidx=2, username='phanlehai', password='haiphanle')
    # a.ont_wan_pppoe_set_account(wanidx=3, username='phanlehai', password='haiphanle')
    # Connect_Keep_Alive |  Connect_on_Demand | Connect_Manually
    # PPPoEManualState: DisConnect | Connect 
    # kwmap = {'wanidx': 'iid', 'mode': 'PPPoEConnectionType', 'lcpecho':'PPPLCPEcho', 'lcpretry':'PPPLCPEchoRetry', 'idle':'IdleTime', 'manual': 'PPPoEManualState'}
    # a.ont_wan_pppoe_set_connection_mode(wanidx=0, mode="Connect_Keep_Alive", lcpecho=50, lcpretry=10)
    # a.ont_wan_pppoe_set_connection_mode(wanidx=0, mode="Connect_on_Demand", idle=120)
    # a.ont_wan_pppoe_set_connection_mode(wanidx=0, mode="Connect_Manually", manual="Connect")
    # a.ont_wan_static_set_ipv4(wanidx=0)
    # a.ont_wan_static_set_ipv4(wanidx=1)
    # {'wanidx': 'iid', 'ip':'externalIPAddress', 'mask': 'subnetMask', 'gateway': 'defaultGateway', 'dnsservers':'DNSServers'}
    # a.ont_wan_static_set_ipv4(wanidx=2, ip='2.2.2.2', mask='255.255.0.0', gateway='2.2.2.3', dnsservers='1.1.1.1,8.8.8.8')
    # {'wanidx': 'iid', 'ip6':'ip6AddrGlobal', 'prefix': 'ip6PrefixLen', 'gateway': 'ip6ManualGwAddr', 'pridns':'ip6DnsPriServer', 'secdns':'ip6DnsSecServer'}
    # a.ont_wan_static_set_ipv6(wanidx=0)
    # a.ont_wan_static_set_ipv6(wanidx=1)
    # a.ont_wan_static_set_ipv6(wanidx=2, ip6='2005::15', prefix=68, gateway='2005::1', pridns='2111::1', secdns='2222::2')
    # a.ont_wan_set_igmp(wanidx=0, proxy=True, proxyql=True)
    # a.ont_wan_set_igmp(wanidx=0, proxy=False, proxyql=False)
    # a.ont_wan_set_igmp(wanidx=1, proxy=True, proxyql=True)
    # a.ont_wan_set_igmp(wanidx=2, proxy=True, proxyql=True)
    # a.ont_wan_set_igmp(wanidx=3, proxy=True, proxyql=True)
    # a.ont_ddns_set_config(enable=True, mode='auto', provider='www.dyn.com', hostname="testdzs.dyn2.com", username='admin2', password='12345678')
    # a.ont_lan_set_ethernet_port_speed_mode(lanidx=4, mode="Auto/Auto")
    # a.ont_lan_set_ethernet_port_speed_mode(lanidx=3, mode="Auto/Auto")
    # a.ont_lan_set_ethernet_port_speed_mode(lanidx=2, mode="Auto/Auto")
    # a.ont_lan_set_ethernet_port_speed_mode(lanidx=1, mode="Auto/Auto")
    # a.ont_lan_set_dhcp_server(enable=True, gateway='192.168.1.1', mask='255.255.255.0', minaddr='192.168.1.3', maxaddr='192.168.1.100')
    # a.ont_lan_set_dhcp_server(dnsmanual=True, pridns='1.2.3.4', secdns='7.7.7.7', lease=1234)
    # a.ont_lan_add_static_dhcp(idx=2, ip='192.168.1.99', mac='01:00:02:02:03:03')
    # a.ont_lan_add_static_dhcp(idx=1, ip='192.168.1.88', mac='01:00:02:02:04:04')
    # a.ont_lan_remove_static_dhcp(idx=1)
    # a.ont_lan_set_ipv6(enable=False)
        # kwmap={'enable':'enable', 'mode':'mode', 'pdenable': 'PDEnable', 'prefix': 'prefix', 'lease': 'lease',
        #         'lladdr': 'br0LinklocalAddr', 'gladdr': 'br0GlobalAddr', 'dnsproxy': 'DnsProxyEnable',
        #         'dnsmanual':'DnsManualEnable', 'pridns': 'DnsPrimary', 'secnds': 'DnsSecondary',
        #         'ula':'ULAEnable', 'ulaprefix': 'ULAPrefix', 'ulaprefixlen': 'ULAPrefixLen'}
    # a.ont_lan_set_ipv6(enable=True, mode='slaac', pdenable=False, prefix='2009:2222:1111::', lease=2000, dnsproxy=False, dnsmanual=True, pridns='2222::1', secdns='3333::1')
    # a.ont_arp_setting_timeout(timeout=222)
    # a.ont_administrator_change_password(username='admin', currentpasswd='2', newpasswd='1', newpasswdconfirm='1')
    # a.ont_web_session_timeout(timeout=600)
    # "DestIp":"8.8.8.8","Netmask":"255.255.255.255","Gateway":"1.1.1.1","Interface":"WAN1","Metric":1,"Activated":true,"iid":1
    # a.ont_static_route_set_entry(idx=2, dstip='9.9.9.9', mask='255.255.255.255', gw='2.2.2.2', interface='LAN', metric=2, active=True)
    # a.ont_static_route_set_entry(idx=1, active=False)
    # a.ont_static_route_remove_entry(idx=2)
    # a.ont_static_route_ipv6_set_entry(idx=2, dstip="2004::2", gw="2004::4", prefix=64, interface='LAN', active=True)
    # a.ont_static_route_ipv6_set_entry(idx=1, active=False)
    # a.ont_static_route_ipv6_remove_entry(idx=1)
    # a.ont_firewall_set_spi_firewall(spi=False, spiv6=False)
    # a.ont_firewall_set_spi_firewall(spi=True, spiv6=True)
    # a.ont_firewall_set_spi_firewall(spi=False)
    # a.ont_dmz_set(interface='WAN1', enable=True, ipaddr='192.168.1.66')
    # a.ont_upnp_setting(enable=True)
        # kwmap={'startport': 'StartPort', 'endport': 'EndPort','localsport': 'LocalSPort', 
        #         'localeport': 'LocalEPort', 'proto': 'Protocol', 'ip': 'LocalIP', 'wanidx': 'eid','idx': 'iid'}
    # a.ont_portforwarding_set_entry(wanidx=1, idx=2, startport=1212, endport=1213, localsport=1212, localeport=1213, ip='192.168.1.21', proto='UDP')
    # a.ont_portforwarding_remove_entry(wanidx=0, idx=1)
    # a.ont_portforwarding_remove_entry(wanidx=1, idx=2)
    # {"ftp": "ftp","sip": "sip","h323": "h323","rtsp": "rtsp","l2tp": "l2tp","ipsec": "ipsec","pptp": "pptp","tftp": "tftp"}
    # a.ont_alg_switch(sip=True, h323=False, rtsp=False, l2tp=True, ipsec=False)
    # a.ont_l2_filter_set_common(enable=False)
    # a.ont_l2_filter_set_common(enable=True, type='Black')
    # a.ont_l2_filter_set_entry(idx=2, enable=True, srcmac='01:00:00:01:00:02', dstmac='1a:bc:aa:11:22:33')
    # a.ont_l2_filter_remove_entry(idx=2)
    # a.ont_url_filter_set_common(enable=False)
    # a.ont_url_filter_set_common(enable=True)
    # a.ont_url_filter_set_entry(idx=1, enable=True, Url="www.tinthethao1.com.vn")
    # a.ont_url_filter_remove_entry(idx=1)
    # a.ont_l3_filter_set_common(enable=True, type='Black')
    # a.ont_l3_filter_set_entry(idx=2, enable=True, srcip='192.168.1.121', dstip='1.1.1.1', srcmask='255.255.255.255', 
    #                             dstmask='255.255.255.255', srcportfrom=12, dstportfrom=12, srcportto=13, dstportto=13, proto='TCP')
    # a.ont_l3_filter_remove_entry(idx=1)

    # a.__logout__()
    # print (a.ont_get_device_info())

# put here to test lib 
if __name__ == '__main__':
    main()