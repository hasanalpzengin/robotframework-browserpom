*** Settings ***
Documentation     Generic helpers.
Library           Collections
Variables         variables.py
Test Tags         smoke

*** Test Cases ***
Greeting Works
    ${greeting}=    Build Greeting    World
    Should Be Equal    ${greeting}    Hello, World!

*** Keywords ***
Build Greeting
    [Arguments]    ${name}    ${punctuation}=!
    RETURN    ${GREETING}, ${name}${punctuation}

Sum Of
    [Arguments]    @{numbers}
    ${total}=    Set Variable    ${0}
    FOR    ${number}    IN    @{numbers}
        ${total}=    Evaluate    ${total} + ${number}
    END
    RETURN    ${total}
