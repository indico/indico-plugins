# Piwik Plugin

The Piwik plugin allows integrating Indico with a Piwik or Matomo instance to
gather statistics about the users accessing Indico or specific Indico events.

## Changelog

### 3.3.5

- Support tracking events and contributions with Matomo custom dimensions instead of custom variables
  (configurable dimension IDs; leaving them empty keeps the previous custom variable behavior)

### 3.3.4

- Support Indico running with `CSP_ENABLED = True`
- Update translations

### 3.3.3

- Update translations

### 3.3.2

- Update translations

### 3.3.1

- Pass `token_auth` via POST instead of query string (more secure, and required by modern Matomo versions)

### 3.3

- Support (and require) Python 3.12

### 3.2.1

- Support Python 3.11

### 3.2

- Update translations

### 3.0

- Initial release for Indico 3.0
