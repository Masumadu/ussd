class UssdInputTestCasesData:
    def new_customer(self):
        return [("*815#", "confirm your phone number")]

    def register_customer(self):
        return [("*815#", "confirm your phone number"), ("1", "Onboarding in progress")]

    def unverified_customer(self):
        return [("*815#", "Onboarding in progress")]

    def customer_no_deposit(self):
        return [("*815#", "make a deposit and complete your order")]

    def customer_single_address(self):
        return [("*815#", "Menu")]

    def customer_multiple_address(self):
        return [("*815#", "choose delivery address")]

    def customer_invalid_option(self):
        return [("@", "Invalid select")]
