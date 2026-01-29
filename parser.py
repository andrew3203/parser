"""
Playwright-based parser for FinanceMarker authentication.
Extracts Bearer token and cookies from the authenticated session.
"""

import asyncio
import errno
import json
import logging
import os
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any

import aiofiles
from playwright.async_api import async_playwright, Browser, Page, BrowserContext
from playwright_stealth import Stealth

from config import settings

logger = logging.getLogger(__name__)

# Global lock to prevent concurrent writes from scheduler/manual refresh
_DB_WRITE_LOCK = asyncio.Lock()


class FinanceMarkerParser:
    """
    Parser for extracting authentication data from FinanceMarker website.
    Uses Playwright with stealth mode to avoid bot detection.
    """
    
    def __init__(self):
        self.url = settings.financemarker_url
        self.login = settings.financemarker_login
        self.password = settings.financemarker_password
        self.headless = settings.playwright_headless
        self.timeout = settings.playwright_timeout
        self.db_path = Path(settings.db_file_path)
        
    async def _random_delay(self, min_ms: int = 500, max_ms: int = 2000):
        """Add random delay to simulate human behavior."""
        delay = random.uniform(min_ms, max_ms) / 1000
        await asyncio.sleep(delay)
    
    async def _simulate_mouse_movement(self, page: Page):
        """Simulate random mouse movement across the page to mimic human behavior."""
        # Generate random coordinates within viewport bounds (1440x900)
        x = random.randint(100, 1340)
        y = random.randint(100, 800)
        
        # Move mouse with random steps
        await page.mouse.move(x, y, steps=random.randint(5, 15))
        await self._random_delay(100, 300)
    
    async def _save_to_db(self, data: Dict[str, Any]):
        """
        Safely save data to database with atomic write and backup.
        
        Args:
            data: Dictionary containing token and cookies
        """
        async with _DB_WRITE_LOCK:
            try:
                self.db_path.parent.mkdir(parents=True, exist_ok=True)

                payload = json.dumps(data, indent=2, ensure_ascii=False)

                # Create backup if file exists
                if self.db_path.exists():
                    backup_path = self.db_path.with_name(self.db_path.name + ".backup")
                    async with aiofiles.open(self.db_path, 'r', encoding='utf-8') as f:
                        backup_content = await f.read()
                    async with aiofiles.open(backup_path, 'w', encoding='utf-8') as f:
                        await f.write(backup_content)
                    logger.info(f"Created backup: {backup_path}")

                # Write to temporary file first (best effort)
                temp_path = self.db_path.with_name(self.db_path.name + ".tmp")
                async with aiofiles.open(temp_path, 'w', encoding='utf-8') as f:
                    await f.write(payload)

                # Prefer atomic replace when possible (same filesystem)
                try:
                    os.replace(temp_path, self.db_path)
                    logger.info(f"Successfully saved data to {self.db_path}")
                    return
                except OSError as e:
                    # On Docker Desktop/macOS a bind-mounted *file* is a mountpoint;
                    # replacing it via rename/replace can fail with EBUSY.
                    if e.errno != errno.EBUSY:
                        raise

                    logger.warning(
                        "Atomic replace failed (mountpoint busy). "
                        "Falling back to direct overwrite of %s",
                        self.db_path,
                    )

                # Fallback: overwrite the target file directly
                async with aiofiles.open(self.db_path, 'w', encoding='utf-8') as f:
                    await f.write(payload)

                # Cleanup temp file if it still exists
                try:
                    temp_path.unlink(missing_ok=True)
                except Exception:
                    pass

                logger.info(f"Successfully saved data to {self.db_path} (non-atomic fallback)")

            except Exception as e:
                logger.error(f"Error saving to database: {e}")
                raise
    
    async def _setup_request_interception(self, page: Page) -> dict:
        """
        Set up request interception to capture API requests and extract token.
        
        Args:
            page: Playwright page object
            
        Returns:
            Dictionary to store intercepted data
        """
        intercepted_data = {"token": None, "cookies": None}
        
        async def handle_request(request):
            # Intercept requests to /api/bonds
            if "/api/bonds" in request.url:
                headers = request.headers
                
                # Extract token from Authorization header
                if "authorization" in headers:
                    auth_header = headers["authorization"]
                    # Remove "Bearer " prefix and keep only the token
                    if auth_header.startswith("Bearer "):
                        intercepted_data["token"] = auth_header[7:]
                    else:
                        intercepted_data["token"] = auth_header
                    
                    logger.info(f"Intercepted token: {intercepted_data['token'][:50]}...")
        
        page.on("request", handle_request)
        return intercepted_data
    
    async def _navigate_and_intercept_token(self, page: Page, context: BrowserContext) -> tuple[str, str]:
        """
        Navigate to bonds page, click OFZ filter and intercept token from API request.
        
        Args:
            page: Playwright page object
            context: Playwright browser context
            
        Returns:
            Tuple of (token, cookies_string)
        """
        try:
            # STEP 1: Navigate to bonds page
            logger.info("[STEP 1] Navigating to bonds page...")
            bonds_url = f"{self.url}/bonds/"
            await page.goto(bonds_url, wait_until='networkidle')
            await self._random_delay(2000, 3000)
            await self._simulate_mouse_movement(page)
            
            # STEP 2: Wait for filters to load
            logger.info("[STEP 2] Waiting for filters to load...")
            ofz_button_selector = 'button.btn-secondary:has-text("ОФЗ")'
            await page.wait_for_selector(ofz_button_selector, timeout=10000)
            await self._random_delay(1000, 2000)
            
            # STEP 3: Click OFZ filter button and wait for API request
            logger.info("[STEP 3] Clicking OFZ filter button...")
            await self._simulate_mouse_movement(page)
            
            # Wait for API request after click
            async with page.expect_request(lambda req: "/api/bonds" in req.url) as request_info:
                await page.click(ofz_button_selector)
            
            # Get intercepted request
            request = await request_info.value
            await self._random_delay(1000, 2000)
            
            # STEP 4: Extract token from headers
            logger.info("[STEP 4] Extracting token from API request...")
            headers = request.headers
            token = None
            
            if "authorization" in headers:
                auth_header = headers["authorization"]
                # Remove "Bearer " prefix
                if auth_header.startswith("Bearer "):
                    token = auth_header[7:]  # Only token without "Bearer "
                else:
                    token = auth_header
                
                logger.info(f"Token extracted: {token[:50]}...")
            else:
                raise Exception("Authorization header not found in API request")
            
            # STEP 5: Extract cookies
            logger.info("[STEP 5] Extracting cookies...")
            cookies = await context.cookies()
            cookie_string = "; ".join([f"{c['name']}={c['value']}" for c in cookies])
            logger.info(f"Extracted {len(cookies)} cookies")
            
            return token, cookie_string
            
        except Exception as e:
            logger.error(f"Error during navigation and token interception: {e}", exc_info=True)
            raise
    
    async def _perform_login(self, page: Page) -> bool:
        """
        Perform login on FinanceMarker website.
        
        Args:
            page: Playwright page object
            
        Returns:
            True if login successful, False otherwise
        """
        try:
            # STEP 1: Navigate to home page
            logger.info(f"[STEP 1] Navigating to {self.url}")
            await page.goto(self.url, wait_until='networkidle')
            await self._random_delay(1500, 2500)
            await self._simulate_mouse_movement(page)
            
            # STEP 2: Click "Войти" button in navigation
            logger.info("[STEP 2] Clicking login button...")
            login_button_selector = 'li.nav-item button.btn-primary:has-text("Войти")'
            
            await page.wait_for_selector(login_button_selector, timeout=10000)
            await self._simulate_mouse_movement(page)
            await page.click(login_button_selector)
            await self._random_delay(2000, 3000)
            
            # STEP 3: Wait for login form to appear
            logger.info("[STEP 3] Waiting for login form...")
            await page.wait_for_selector('h1:has-text("Войти в аккаунт")', timeout=10000)
            await self._random_delay(1000, 1500)
            
            # STEP 4: Fill in email
            logger.info("[STEP 4] Filling email...")
            email_input = 'input#email[type="email"]'
            await page.wait_for_selector(email_input)
            await self._simulate_mouse_movement(page)
            
            # Click on field to focus
            await page.click(email_input)
            await self._random_delay(300, 600)
            
            # Type email character by character to simulate human typing
            for char in self.login:
                await page.type(email_input, char, delay=random.randint(50, 150))
            
            await self._random_delay(500, 1000)
            
            # STEP 5: Fill in password
            logger.info("[STEP 5] Filling password...")
            password_input = 'input#password[type="password"]'
            await self._simulate_mouse_movement(page)
            await page.click(password_input)
            await self._random_delay(300, 600)
            
            # Type password character by character
            for char in self.password:
                await page.type(password_input, char, delay=random.randint(50, 150))
            
            await self._random_delay(800, 1500)
            
            # STEP 6: Click "Войти в аккаунт" button
            logger.info("[STEP 6] Submitting login form...")
            submit_button = 'button[type="submit"]:has-text("Войти в аккаунт")'
            await self._simulate_mouse_movement(page)
            await page.click(submit_button)
            
            # STEP 7: Wait for successful authentication
            # Wait for navigation or appearance of element that exists only after auth
            try:
                # Wait for either redirect or main menu to appear
                await page.wait_for_selector('a[href="/overview/"]', timeout=15000)
                logger.info("[STEP 7] Login successful - main menu appeared")
                await self._random_delay(2000, 3000)
                return True
            except Exception as e:
                logger.error(f"Failed to detect successful login: {e}")
                return False
            
        except Exception as e:
            logger.error(f"Error during login: {e}", exc_info=True)
            return False
    
    async def _parse_jwt_expiration(self, token: str) -> str:
        """
        Parse JWT token and extract expiration time.
        
        Args:
            token: JWT token (without "Bearer " prefix)
            
        Returns:
            ISO format expiration date
        """
        try:
            import base64
            
            # JWT consists of three parts: header.payload.signature
            parts = token.split('.')
            if len(parts) != 3:
                logger.warning("Invalid JWT format, using default expiration")
                return (datetime.utcnow() + timedelta(days=7)).isoformat() + "Z"
            
            # Decode payload (second part)
            payload = parts[1]
            # Add padding if needed
            padding = 4 - (len(payload) % 4)
            if padding != 4:
                payload += '=' * padding
            
            # Decode base64
            decoded = base64.b64decode(payload)
            payload_data = json.loads(decoded)
            
            # Extract exp (unix timestamp)
            if 'exp' in payload_data:
                exp_timestamp = payload_data['exp']
                exp_datetime = datetime.fromtimestamp(exp_timestamp)
                exp_iso = exp_datetime.isoformat() + "Z"
                logger.info(f"Token expires at: {exp_iso}")
                return exp_iso
            else:
                logger.warning("No 'exp' field in JWT, using default")
                return (datetime.utcnow() + timedelta(days=7)).isoformat() + "Z"
                
        except Exception as e:
            logger.error(f"Error parsing JWT: {e}")
            return (datetime.utcnow() + timedelta(days=7)).isoformat() + "Z"
    
    async def parse(self) -> Dict[str, str]:
        """
        Main parsing method. Performs complete authentication flow.
        
        Returns:
            Dictionary with 'token' and 'cookies' keys
            
        Raises:
            Exception: If parsing fails
        """
        browser = None
        playwright_instance = None
        page = None
        
        try:
            logger.info("Starting FinanceMarker parsing...")
            
            # Initialize Playwright
            playwright_instance = await async_playwright().start()
            
            # Launch browser
            browser = await playwright_instance.chromium.launch(
                headless=self.headless,
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                ]
            )
            
            # Create context with standard MacBook resolution
            context = await browser.new_context(
                viewport={'width': 1440, 'height': 900},
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
                locale='ru-RU',
                timezone_id='Europe/Moscow',
            )
            
            # Create page
            page = await context.new_page()
            
            # Apply stealth mode
            stealth_config = Stealth()
            await stealth_config.apply_stealth_async(page)
            
            page.set_default_timeout(self.timeout)
            
            # STEP 1: Perform login
            login_success = await self._perform_login(page)
            if not login_success:
                raise Exception("Login failed")
            
            # STEP 2: Navigate to bonds and intercept token
            token, cookies = await self._navigate_and_intercept_token(page, context)
            
            if not token:
                raise Exception("Failed to extract token from API request")
            
            # STEP 3: Parse JWT for expiration
            expires_at = await self._parse_jwt_expiration(token)
            
            # STEP 4: Prepare final data
            # Token is saved WITH "Bearer " prefix for API usage
            data = {
                "token": f"Bearer {token}",
                "cookies": cookies,
                "updated_at": datetime.utcnow().isoformat() + "Z",
                "expires_at": expires_at,
            }
            
            # STEP 5: Save to database
            await self._save_to_db(data)
            
            logger.info("=" * 60)
            logger.info("Parsing completed successfully!")
            logger.info(f"Token: Bearer {token[:50]}...")
            logger.info(f"Cookies count: {len(cookies.split(';'))} cookies")
            logger.info(f"Expires at: {expires_at}")
            logger.info("=" * 60)
            
            return data
            
        except Exception as e:
            logger.error(f"Parsing failed: {e}", exc_info=True)
            # Save screenshot on error for debugging
            if page:
                try:
                    screenshot_path = f"error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                    await page.screenshot(path=screenshot_path)
                    logger.error(f"Screenshot saved to {screenshot_path}")
                except Exception as screenshot_error:
                    logger.error(f"Failed to save screenshot: {screenshot_error}")
            raise
            
        finally:
            # Cleanup
            if browser:
                await browser.close()
                logger.info("Browser closed")
            if playwright_instance:
                await playwright_instance.stop()
                logger.info("Playwright stopped")
    
    async def validate_token(self, token: str) -> bool:
        """
        Validate if the token is still valid.
        
        Args:
            token: Bearer token to validate
            
        Returns:
            True if token is valid, False otherwise
        """
        # TODO: Implement token validation
        # Could make a test API request to FinanceMarker
        # to check if token is still valid
        
        logger.warning("Token validation not yet implemented")
        return True


# Convenience function for direct usage
async def parse_finance_marker() -> Dict[str, str]:
    """
    Convenience function to parse FinanceMarker authentication.
    
    Returns:
        Dictionary with authentication data
    """
    parser = FinanceMarkerParser()
    return await parser.parse()


if __name__ == "__main__":
    # For testing purposes
    async def main():
        try:
            result = await parse_finance_marker()
            print("Parsing successful!")
            print(f"Token: {result['token'][:50]}...")
            print(f"Cookies length: {len(result['cookies'])} chars")
        except Exception as e:
            print(f"Parsing failed: {e}")
    
    asyncio.run(main())
