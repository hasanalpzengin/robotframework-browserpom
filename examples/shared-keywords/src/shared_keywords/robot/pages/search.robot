*** Settings ***
Library           BrowserPOM
Library           shared_keywords.pages.SearchPage    AS    SearchPage
Resource          ../common.robot
Suite Setup       New Page    https://example.com/search
Test Tags         regression

*** Variables ***
${QUERY}          robot framework

*** Test Cases ***
Search Finds Results
    Search And Count Results

*** Keywords ***
Search And Count Results
    [Arguments]    ${text}=${QUERY}
    SearchPage.Go To Page
    SearchPage.Search For    ${text}
    ${count}=    Get Element Count    ${SearchPage.results}
    RETURN    ${count}
