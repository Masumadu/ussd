from app import constants
from tests.base_test_case import BaseTestCase


class TestMtnView(BaseTestCase):
    url = "/mtn"

    async def test_new_customer(self):
        for input_, expected in self.ussd_input_test_cases.new_customer():
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data_not_found(),
                        self.mock_crm_service.get_lead_data_not_found(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertIsInstance(response_data, dict)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIn(expected, msg)

    async def test_register_customer(self):
        for input_, expected in self.ussd_input_test_cases.register_customer():
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data_not_found(),
                        self.mock_crm_service.get_lead_data_not_found(),
                        self.mock_crm_service.create_lead(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertIn(expected, msg)

    async def test_register_customer_invalid_option(self):
        input_case = (
            self.ussd_input_test_cases.new_customer()
            + self.ussd_input_test_cases.customer_invalid_option()
        )
        for input_, expected in input_case:
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data_not_found(),
                        self.mock_crm_service.get_lead_data_not_found(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertIn(expected, msg)

    async def test_unverified_customer(self):
        for input_, expected in self.ussd_input_test_cases.unverified_customer():
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data_not_found(),
                        self.mock_crm_service.get_lead_data(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertIn(expected, msg)

    async def test_customer_no_deposit(self):
        for input_, expected in self.ussd_input_test_cases.customer_no_deposit():
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data_no_deposit(),
                        self.mock_crm_service.get_previous_order_not_found(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertIn(expected, msg)

    async def test_customer_single_address_menu(self):
        for (
            input_,
            expected,
        ) in self.ussd_input_test_cases.customer_single_address_menu():
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data_single_deposit_address(),
                        self.mock_crm_service.get_previous_order_not_found(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertIn(expected, msg)

    async def test_customer_multiple_address_menu(self):
        for (
            input_,
            expected,
        ) in self.ussd_input_test_cases.customer_multiple_address_menu():
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data(),
                        self.mock_crm_service.get_previous_order_not_found(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertIn(expected, msg)

    async def test_customer_single_address_deposit_no_order_menu(self):
        input_case = (
            self.ussd_input_test_cases.customer_single_address_deposit_no_order_menu()
        )
        for input_, expected in input_case:
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data_single_deposit_address(),
                        self.mock_crm_service.get_previous_order_not_found(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertIsInstance(response_data, dict)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertTrue(all(item in msg for item in expected.split("|")))

    async def test_customer_single_address_deposit_previous_order_menu(self):
        input_case = (
            self.ussd_input_test_cases.customer_single_address_deposit_previous_order_menu()
        )
        for input_, expected in input_case:
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data_single_deposit_address(),
                        self.mock_crm_service.get_previous_order(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertIsInstance(response_data, dict)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertTrue(all(item in msg for item in expected.split("|")))

    async def test_customer_multiple_address(self):
        for input_, expected in self.ussd_input_test_cases.customer_multiple_address():
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data(),
                        self.mock_crm_service.get_previous_order_not_found(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertIn(expected, msg)

    async def test_customer_multiple_address_invalid_option(self):
        input_case = (
            self.ussd_input_test_cases.customer_multiple_address()
            + self.ussd_input_test_cases.customer_invalid_option()
        )
        for input_, expected in input_case:
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data(),
                        self.mock_crm_service.get_previous_order_not_found(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertIn(expected, msg)

    async def test_customer_multiple_address_deposit_no_order_menu(self):
        input_case = (
            self.ussd_input_test_cases.customer_multiple_address_deposit_no_order_menu()
        )
        for input_, expected in input_case:
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data(),
                        self.mock_crm_service.get_previous_order_not_found(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertTrue(all(item in msg for item in expected.split("|")))

    async def test_customer_multiple_address_deposit_previous_order_menu(self):
        input_case = (
            self.ussd_input_test_cases.customer_multiple_address_deposit_previous_order_menu()
        )
        for input_, expected in input_case:
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data(),
                        self.mock_crm_service.get_previous_order(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertTrue(all(item in msg for item in expected.split("|")))

    async def test_customer_support(self):
        for input_, expected in self.ussd_input_test_cases.customer_support():
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data_single_deposit_address(),
                        self.mock_crm_service.get_previous_order(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertIn(expected, msg)
            self.assertTrue(all(item in msg for item in expected.split("|")))

    async def test_customer_no_active_order_status(self):
        for input_, expected in self.ussd_input_test_cases.customer_no_order_status():
            with self.subTest(input_=input_, expected=expected):
                with self.test_client as test_client:
                    self.mock_client.send.side_effect = [
                        self.mock_crm_service.get_customer_data_single_deposit_address(),
                        self.mock_crm_service.get_previous_order(),
                        self.mock_crm_service.get_active_order_not_found(),
                    ]
                    response = test_client.post(
                        self.url, json=self.ussd_test_data.mtn_callback(msg=input_)
                    )
                response_data = response.json()
                print(response_data)
                msg: str = response_data.get("data").get("inboundResponse")
            self.assertEquals(response.status_code, 200)
            self.assertLessEqual(len(msg.strip()), constants.MTN_CHARACTER_LIMIT)
            self.assertIsInstance(response_data, dict)
            self.assertIn(expected, msg)
            self.assertTrue(all(item in msg for item in expected.split("|")))
