async def authorize_fake_google_drive(page, sign_in_link, account, transition_timeout):
    """Complete the Google sign-in popup on FakeGoogleDrive by choosing the given account."""
    async with page.expect_popup() as popup_info:
        await sign_in_link.click()
    popup = await popup_info.value
    await popup.locator(f'//button[@name = "account" and @value = "{account}"]').click()
    await popup.wait_for_event('close', timeout=transition_timeout)
