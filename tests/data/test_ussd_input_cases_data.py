class UssdInputTestCasesData:
    def new_customer(self):
        return [("*815#", "confirm your phone number")]

    def register_customer(self):
        return [("*815#", "confirm your phone number"), ("1", "Onboarding in progress")]

    def unverified_customer(self):
        return [("*815#", "Onboarding in progress")]

    def customer_no_deposit(self):
        return [("*815#", "make a deposit and complete your order")]

    def customer_invalid_option(self):
        return [("@", "Invalid select")]

    def customer_single_address_menu(self):
        return [("*815#", "Menu")]

    def customer_multiple_address_menu(self):
        return [("*815#", "choose delivery address"), ("2", "Menu")]

    def customer_single_address_deposit_no_order_menu(self):
        return [("*815#", "Menu|New Order|Order Status|Contact Us")]

    def customer_single_address_deposit_previous_order_menu(self):
        return [("*815#", "Menu|Repeat Order|Order Status|Contact Us")]

    def customer_multiple_address_deposit_no_order_menu(self):
        return [
            ("*815#", "choose delivery address"),
            ("1", "Menu|New Order|Order Status|Contact Us"),
        ]

    def customer_multiple_address_deposit_previous_order_menu(self):
        return [
            ("*815#", "choose delivery address"),
            ("2", "Menu|New Order|Repeat Order|Order Status|Contact Us"),
        ]

    def customer_support(self):
        return [("*815#", "Contact Us"), ("3", "contacting customer care")]

    def customer_no_order_status(self):
        return [("*815#", "Order Status"), ("2", "contacting customer care")]
