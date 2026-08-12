# Validations
> Client-side validation rules for the SpeakAssist overlay.

## Purpose

- Defines the client-side validation rules.
- Defines the error presentation.

## Scope

Includes:

- Idle State form validation.
- Hotkey validation.

Excludes:

- Backend validation rules. See `docs/backend/VALIDATIONS.md`.

## Definitions

- `trim` = Remove leading and trailing whitespace.

## Strategy

- Client-side validation is a subset of backend validation.
- The backend remains the authority and validates again.
- Inline errors render under the related field in Spanish.

## Context Field

| Rule | Value |
|------|-------|
| Type | string |
| Required | yes |
| Trimming | applied before validation |
| Min length after trim | 1 character |
| Max length after trim | 10000 characters |
| Empty after trim | field error |

## Model Field

| Rule | Value |
|------|-------|
| Required | yes |
| Unselected | field error |
| Not in the loaded model list | field error |

## Language Field

| Rule | Value |
|------|-------|
| Allowed values | `auto`, `en`, `pt` |
| Invalid value | field error |

## Answer Level Field

| Rule | Value |
|------|-------|
| Optional | yes ("Sin nivel" default, maps to null) |
| Allowed values | `a1`, `a2`, `b1`, `b2`, `c1`, `c2` |
| Rendered only | inside the "Añadir contexto" toggle |

## Submit Rules

- The Start Session button is disabled while any field is invalid.
- Validation runs on submit and on blur for touched fields.
- A submit attempt with an empty context or model shows inline errors.

## Hotkey Validation

- The captured hotkey MUST contain at least one modifier and one key.
- Supported modifiers: `Ctrl`, `Alt`, `Shift`.
- Supported keys: `A` to `Z`, `0` to `9`.
- A duplicate or invalid combination shows a field error and keeps the previous value.

## Error Presentation

- Inline errors are placed under the field.
- Inline errors use `danger` color from `DESIGN.md`.
- The invalid field receives an `aria-invalid` attribute.

## Related Documents

- `docs/backend/VALIDATIONS.md`
- `COMPONENTS.md`
- `I18N.md`