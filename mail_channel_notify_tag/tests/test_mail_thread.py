from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("mail_thread")
class TestMailThread(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.member_user = (
            cls.env["res.users"]
            .with_context(mail_create_nolog=True)
            .create(
                {
                    "name": "Channel Member",
                    "login": "channel_member_test",
                    "email": "member@test.com",
                    "notification_type": "email",
                }
            )
        )
        cls.member_partner = cls.member_user.partner_id
        cls.channel = cls.env["discuss.channel"].create(
            {
                "name": "Test Notify Channel",
                "channel_type": "channel",
            }
        )
        cls.channel.add_members(partner_ids=cls.member_partner.ids)
        cls.open_channel = cls.env["discuss.channel"].create(
            {"name": "Open Channel", "channel_type": "channel", "group_public_id": False}
        )
        cls.open_channel.add_members(partner_ids=cls.member_partner.ids)
        cls.partner = cls.env.user.partner_id
        cls.portal_user = new_test_user(cls.env, login="channel_portal_test", groups="base.group_portal")

    def test_01_message_post_without_channel_ids(self):
        """Messages without channel_ids should not appear in the channel."""
        initial_count = len(self.channel.message_ids)
        self.partner.message_post(subject="No Channel", body="No repost expected")
        self.assertEqual(len(self.channel.message_ids), initial_count)

    def test_02_message_post_with_channel_ids(self):
        """Messages with channel_ids should be reposted to the mentioned channel."""
        self.partner.message_post(
            subject="Test Channel IDs",
            body="Test Message",
            channel_ids=self.channel.ids,
        )
        msg = self.channel.message_ids[0]
        self.assertIn("Test Message", msg.body)

        private_channel = self.env["discuss.channel"].create({"name": "Private", "channel_type": "group"})
        private_messages = private_channel.message_ids
        self.partner.with_user(self.member_user).sudo().message_post(
            body="Member mention", message_type="comment", channel_ids=(self.channel | private_channel).ids
        )
        self.assertIn("Member mention", self.channel.message_ids[0].body, "Channel member lost the repost")
        self.assertEqual(private_channel.message_ids, private_messages, "Member reposted into an unreadable channel")

    def test_03_email_notification_queued(self):
        """Channel members with email preference should get a queued mail.mail."""
        self.partner.message_post(
            subject="Email Test",
            body="Email Notification",
            channel_ids=self.channel.ids,
        )
        mail = self.env["mail.mail"].search([("recipient_ids", "in", self.member_partner.ids)])
        self.assertTrue(mail, "Email notification should be queued for channel member")

    def test_04_mention_unreadable_channel_is_dropped(self):
        """Users who cannot read a channel cannot post into it or mail its members by mentioning it."""
        initial_messages = self.channel.message_ids
        message = (
            self.partner.with_user(self.portal_user)
            .sudo()
            .message_post(body="Portal mention", message_type="comment", channel_ids=self.channel.ids)
        )
        self.assertEqual(self.channel.message_ids, initial_messages, "Portal user reposted into the channel")
        self.assertNotIn(
            self.member_partner,
            message.notification_ids.res_partner_id,
            "Portal user notified the channel members",
        )

        open_messages = self.open_channel.message_ids
        message = (
            self.partner.with_user(self.portal_user)
            .sudo()
            .message_post(body="Portal open mention", message_type="comment", channel_ids=self.open_channel.ids)
        )
        self.assertEqual(
            self.open_channel.message_ids, open_messages, "Portal user reposted into an open channel they are not in"
        )
        self.assertNotIn(
            self.member_partner,
            message.notification_ids.res_partner_id,
            "Portal user notified the members of an open channel they are not in",
        )

        self.open_channel.add_members(partner_ids=self.portal_user.partner_id.ids)
        self.partner.with_user(self.portal_user).sudo().message_post(
            body="Portal member mention", message_type="comment", channel_ids=self.open_channel.ids
        )
        self.assertIn("Portal member mention", self.open_channel.message_ids[0].body, "Portal member lost the repost")

    def test_05_context_mention_of_unreadable_channel_notifies_nobody(self):
        """A notification sent in sudo with an injected channel mention ignores channels the user cannot read."""
        message = (
            self.partner.with_user(self.portal_user)
            .with_context(mentioned_channel_ids=self.channel.ids)
            .sudo()
            .message_notify(body="Portal context mention", partner_ids=self.partner.ids)
        )
        self.assertNotIn(
            self.member_partner,
            message.notification_ids.res_partner_id,
            "Portal user notified the channel members through the context",
        )

        message = (
            self.partner.with_user(self.portal_user)
            .with_context(mentioned_channel_ids=self.open_channel.ids)
            .sudo()
            .message_notify(body="Portal open context mention", partner_ids=self.partner.ids)
        )
        self.assertNotIn(
            self.member_partner,
            message.notification_ids.res_partner_id,
            "Portal user notified the members of an open channel they are not in through the context",
        )
