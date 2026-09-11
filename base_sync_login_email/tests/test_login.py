from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("login")
class TestLogin(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.original_email = "original.email@example.com"
        cls.new_email = "new.email@example.com"
        cls.user = new_test_user(cls.env, login=cls.original_email, context={"no_reset_password": True})
        cls.partner = cls.user.partner_id

    def test_01_restrict_email_edition_internal_user(self):
        """Ensure a partner email cannot be changed if such partner is linked to an internal user"""
        error_msg = "It's not possible to change this contact's email"
        with self.assertRaisesRegex(ValidationError, error_msg):
            self.partner.email = self.new_email

    def test_02_sync_login_and_email(self):
        """If a user login is updated, the partner's email should be updated accordingly"""
        self.assertEqual(self.partner.email, self.original_email)
        self.user.login = self.new_email
        self.assertEqual(self.partner.email, self.new_email)

    def test_03_edit_nonemail_login(self):
        """If the user login is not an email, partner's email shouldn't be updated and should be editable"""
        self.user.login = "nonemail.login"
        self.assertEqual(self.partner.email, self.original_email)
        self.partner.email = self.new_email
        self.assertEqual(self.partner.email, self.new_email)

    def test_04_edit_email_case_insensitive(self):
        """Editing a partner's email should be allowed if only the letter casing is being changed"""
        self.user.login = self.new_email.upper()
        self.assertEqual(self.partner.email, self.new_email.upper())
        self.partner.email = self.new_email
        self.partner.email = self.new_email.title()
        error_msg = "It's not possible to change this contact's email"
        with self.assertRaisesRegex(ValidationError, error_msg):
            self.partner.email = self.original_email

    def test_05_data_files_skip_constraint(self):
        """Loading data files must never block a module installation, even if they desync email and login"""
        self.partner.with_context(install_mode=True).email = self.new_email
        self.assertEqual(self.partner.email, self.new_email, "Email of an existing user's partner not written")
        partner = self.env["res.partner"].create({"name": "Data Partner", "email": "data.partner@example.com"})
        user = (
            self.env["res.users"]
            .with_context(no_reset_password=True, install_mode=True)
            .create(
                {
                    "name": "Data User",
                    "login": "data.user@example.com",
                    "partner_id": partner.id,
                    "group_ids": [Command.set([self.env.ref("base.group_user").id])],
                }
            )
        )
        self.assertEqual(user.partner_id, partner, "New user not linked to the existing partner")
        self.assertEqual(partner.email, "data.partner@example.com", "Partner email changed when creating the user")
        error_msg = "It's not possible to change this contact's email"
        with self.assertRaisesRegex(ValidationError, error_msg):
            partner.email = "another.email@example.com"
