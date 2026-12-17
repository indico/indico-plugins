# OwnCloud integration plugin

This plugin enables integration with an ownCloud server, for the purpose of
attaching materials to an event or category. A new "from the cloud" button
shows up in the materials section which enables managers to log into their
ownCloud account and pick files from their personal storage. Those files will
be copied as attachments.

## Setting up CERNBox

This plugin embeds the CERNBox web interface in an iframe, using its
`inline-attach` embed mode. This mode is a CERNBox addition to ownCloud Web.
When "Add" is clicked, the plugin asks CERNBox for the selected files, and
CERNBox answers with signed download URLs. The plugin downloads the files from
these URLs and stores them as attachments.

Set the "CERNBox URL" setting to the CERNBox web URL, for example
`https://cernbox.cern.ch`. The plugin only downloads files from the host of
this URL. CERNBox must allow Indico in its `frame-ancestors` CSP directive and
have URL signing enabled.

## Changelog

### 3.3.5

- Add a whitelist for the file retrieval host
- Embed the CERNBox web interface instead of the separate File-picker, which
  is being retired

### 3.3.4

- Update translations

### 3.3.3

- Adapt to Indico 3.3.7 changes

### 3.3.2

- Update translations

### 3.3.1

- Update translations

### 3.3

- Adapt to changes in Indico 3.3
- Support (and require) Python 3.12

### 3.2.2

- Support Python 3.11

## 3.2.1

- Disable the confirmation button in the 'add files' dialog if the File-picker
  is working or selection is empty

### 3.2

- Initial release for Indico 3.2
