# Changelog

All notable changes to this project are documented in this file.

## v1.0.1 (2026-12-06)

### Fix

- **panel**: use icon picker with autocomplete in cabinet form (#75)

## v1.0.0 (2026-12-06)

### BREAKING CHANGE

- POST /api/farmaciola/medicines is replaced by
POST /api/farmaciola/cabinets/{cabinet_id}/medicines; GET
/api/farmaciola/medicines now aggregates all cabinets.

### Feat

- support multiple cabinets (farmaciolas) (#74)

## v0.11.0 (2026-09-11)

### Feat

- support multiple notify targets for expiry reminders (#53)

## v0.10.1 (2026-08-25)

### Fix

- declare `http`/`frontend` dependencies and config-entry schema for hassfest
- sort integration manifest keys for hassfest

### Chore

- add HACS brand assets, Validate workflow, and Spain/HA version metadata

## v0.10.0 (2026-08-25)

### Feat

- add hacs.json for HACS validation

## v0.9.1 (2026-06-01)

### Feat

- **panel**: label Reminder settings header button **Reminders** (was icon-only)
- **panel**: cache-bust `panel.js` with integration version after updates

## v0.9.0 (2026-06-01)

### Feat

- add panel notification settings for expiry reminders (#21)
- **scheduler**: respect panel notification preferences instead of always sending both channels

## v0.8.5 (2026-06-01)

### Fix

- revert pytest-asyncio to 1.3.0 (compatible with pytest 9)

## v0.8.4 (2026-05-04)

### Fix

- **tests**: add voluptuous to test requirements
- **tests**: remove unused result variables to satisfy ruff F841

## v0.8.3 (2026-05-04)

### Fix

- close Detail modal on Escape key press

## v0.8.2 (2026-04-30)

### Fix

- **release**: trigger patch bump on style: commits

## v0.8.1 (2026-04-13)

### Fix

- **ci**: handle non-bumping commits and fix bump_message template

## v0.8.0 (2026-04-08)

### Feat

- **frontend**: extend search to include description fields with name-first sorting

## v0.7.2 (2026-04-08)

### Fix

- **expiry**: treat medicines as expired only after their month has fully passed

## v0.7.1 (2026-04-08)

### Fix

- strip foto_manual from list endpoint to fix slow panel load

## v0.7.0 (2026-04-08)

### Feat

- add "Sin fecha de caducidad" option to medicines

## v0.6.0 (2026-04-07)

### Feat

- add farmaciola-card Lovelace custom card

## v0.5.1 (2026-04-07)

### Fix

- input selector rerender

## v0.5.0 (2026-04-07)

### Feat

- add dashboard stats bar with expiry filters to panel

## v0.4.5 (2026-04-07)

### Fix

- stop re-rendering form on every keystroke in CIMA search input

### Refactor

- remove LLM/Claude remnants and clean up config flow

## v0.4.4 (2026-04-07)

### Fix

- enhance HTTP registration and error handling in Farmaciola integration

## v0.4.3 (2026-04-07)

### Refactor

- remove Claude API key handling from config flow and related components, update UI and translations for notification service only

## v0.4.2 (2026-04-07)

### Fix

- update CLAUDE_MODEL alias and enhance error logging for LLMClient

## v0.4.1 (2026-04-07)

### Fix

- enhance error handling and validation for LLMClient API key, update translations for error messages

## v0.4.0 (2026-04-07)

### Feat

- improve LLMClient initialization and config flow handling for optional API key

## v0.3.2 (2026-04-07)

### Fix

- fix config flow

## v0.3.1 (2026-04-07)

### Fix

- update documentation URL and format requirements in manifest.json

## v0.3.0 (2026-04-07)

### Feat

- enhance project setup with VS Code integration and improve error handling for AsyncAnthropic
- add FarmaciolaPanel vanilla JS web component
- wire all components in async_setup_entry
- add config flow with Claude API key validation
- add REST API views for medicines and CIMA proxy
- add expiry scheduler with 7-day notification window
- add LLMClient for Claude summary generation
- add CimaClient with search and detail
- add FarmaciolaStorage CRUD layer

### Fix

- preserve created_at on update, add save assertions to tests

## v0.2.0 (2026-04-07)

### Feat

- scaffold farmaciola integration
