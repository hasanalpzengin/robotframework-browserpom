*** Settings ***
Documentation       UIObject iteration preserves subclass behavior and parent locators.
Library             BrowserPOM
Library             Collections
Library             DateTime
Test Setup          New Page    file:///${CURDIR}/variables.html
Test Teardown       Close Page
Suite Teardown      Close Browser


*** Variables ***
${BROWSERPOM_RETRY_ASSERTIONS_FOR}    5s


*** Test Cases ***
Verify Runtime Variable Support - Retry Assertions For 5s
    [Documentation]    This test case verifies the support for runtime variable to configure the Browser Library.
    ...    For this test case we set the "retry_assertions_for" parameter to 5 seconds (default is 1s).
    ...    The test fails if the "Get Text" keyword call takes less than 5s!
    ${start_time}    DateTime.Get Current Date    result_format=datetime
    Run Keyword And Ignore Error
    ...    Get Text    id=any-text    ==    AssertionDoesNotSucceed
    ${end_time}    DateTime.Get Current Date    result_format=datetime
    ${duration: bool}    BuiltIn.Evaluate    ($end_time - $start_time).total_seconds() >= 5.0
    IF    not $duration    BuiltIn.Fail    Assertion must be retried for 5s seconds!
