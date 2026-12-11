// This file is part of the Indico plugins.
// Copyright (C) 2002 - 2026 CERN
//
// The Indico plugins are free software; you can redistribute
// them and/or modify them under the terms of the MIT License;
// see the LICENSE file for more details.

/* global alertPopup:false */

// eslint-disable-next-line import/unambiguous
window.setupOwncloudFilePickerWidget = ({
  filepickerUrl,
  fieldId,
  signingErrorMessage,
  nothingSelectedMessage,
  removeLabel,
}) => {
  const filepickerOrigin = new URL(filepickerUrl).origin;
  const iframe = document.getElementById(`${fieldId}-file-picker`);
  const filesInput = document.getElementById(`${fieldId}-files`);
  const collectButton = document.getElementById(`${fieldId}-collect`);
  const fileList = document.getElementById(`${fieldId}-list`);
  const $form = $(filesInput.form);
  // CERNBox forgets the selection when another folder is opened, so the files are kept here,
  // by their CERNBox id, so that a file selected twice is only added once
  const files = new Map();
  let pendingRequest = null;
  let selectionReceived = false;

  const requestSelection = reason => {
    pendingRequest = reason;
    iframe.contentWindow.postMessage({name: 'owncloud-embed:request-selection'}, filepickerOrigin);
  };

  const renderFiles = () => {
    fileList.replaceChildren(
      ...Array.from(files, ([id, {name}]) => {
        const removeButton = document.createElement('button');
        removeButton.type = 'button';
        removeButton.className = 'i-button borderless danger icon-remove';
        removeButton.title = removeLabel;
        removeButton.addEventListener('click', () => {
          files.delete(id);
          renderFiles();
        });
        const item = document.createElement('li');
        item.append(name, removeButton);
        return item;
      })
    );
    filesInput.value = Array.from(files.values(), ({url}) => url).join('\n');
  };

  collectButton.addEventListener('click', () => requestSelection('collect'));

  // CERNBox only sends the selected files, with signed download URLs, when asked for them.
  // So the first submit asks for them, and the form is submitted again once they arrive.
  $form.on('ajaxForm:validateBeforeSubmit', evt => {
    if (selectionReceived) {
      selectionReceived = false;
      return;
    }
    evt.preventDefault();
    requestSelection('submit');
  });

  window.addEventListener('message', message => {
    if (
      !pendingRequest ||
      message.origin !== filepickerOrigin ||
      message.source !== iframe.contentWindow ||
      !message.data ||
      message.data.name !== 'owncloud-embed:select'
    ) {
      return;
    }
    const reason = pendingRequest;
    pendingRequest = null;

    // CERNBox still sends a file whose URL could not be signed, but without a URL
    const resources = message.data.data;
    if (!resources.every(resource => resource.downloadURL)) {
      alertPopup(signingErrorMessage);
      return;
    }
    if (reason === 'collect' && !resources.length) {
      alertPopup(nothingSelectedMessage);
      return;
    }
    resources.forEach(resource => files.set(resource.id, {name: resource.name, url: resource.downloadURL}));
    renderFiles();
    if (reason === 'submit') {
      selectionReceived = true;
      $form.submit();
    }
  });
};
