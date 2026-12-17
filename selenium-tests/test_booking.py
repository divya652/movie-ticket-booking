"""End-to-end test: sign up, book a seat, then cancel it so the test can run again."""
import os, uuid
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

URL = os.getenv("BASE_URL", "http://localhost:3000")


@pytest.fixture
def driver():
    opts = webdriver.ChromeOptions()
    if os.getenv("HEADLESS", "true") == "true":
        opts.add_argument("--headless=new")
    for a in ["--no-sandbox", "--disable-dev-shm-usage", "--window-size=1280,1000"]:
        opts.add_argument(a)
    d = webdriver.Chrome(options=opts)
    yield d
    d.quit()


def test_book_and_cancel(driver):
    wait = WebDriverWait(driver, 20)
    click = lambda by, sel: wait.until(EC.element_to_be_clickable((by, sel))).click()
    driver.get(URL)
    wait.until(EC.presence_of_element_located((By.ID, "name"))).send_keys("Selenium")
    driver.find_element(By.ID, "email").send_keys(f"test-{uuid.uuid4().hex}@example.com")
    driver.find_element(By.ID, "password").send_keys("secret123")
    click(By.ID, "submit")
    click(By.ID, "movie-m1")
    click(By.ID, "show-m1s1")
    click(By.CSS_SELECTOR, ".seat:not(:disabled)")
    click(By.ID, "book")
    wait.until(EC.text_to_be_present_in_element((By.ID, "message"), "Booking confirmed"))
    click(By.XPATH, "//button[text()='Cancel']")
    wait.until(EC.text_to_be_present_in_element((By.ID, "message"), "Booking cancelled"))
