# This file is part of the Indico plugins.
# Copyright (C) 2020 - 2026 CERN and ENEA
#
# The Indico plugins are free software; you can redistribute
# them and/or modify them under the terms of the MIT License;
# see the LICENSE file for more details.

import pytest

from indico.modules.events.ical import generate_event_component

from indico_vc_zoom.util import get_url_data_args


@pytest.fixture
def create_meeting(create_vc_room_with_assoc, zoom_user):
    def _create(obj, name='Main', meeting_id=123, visibility='everyone'):
        room, assoc = create_vc_room_with_assoc(obj, zoom_user, auto_register=False)
        room.name = name
        room.data = {
            **room.data,
            'zoom_id': meeting_id,
            'password': f'code{meeting_id}',
            **get_url_data_args(f'https://example.com/j/{meeting_id}?pwd=token{meeting_id}'),
        }
        assoc.data = {'password_visibility': visibility}
        return assoc

    return _create


def test_ical_export(dummy_event, create_meeting):
    create_meeting(dummy_event, visibility='logged_in')
    assert 'Zoom:' not in generate_event_component(dummy_event)['description']
    component = generate_event_component(dummy_event, skip_access_check=True)
    assert component['description'].endswith('\n\nZoom: https://example.com/j/123?pwd=token123')

    create_meeting(dummy_event, 'Overflow', 456, 'no_one')
    component = generate_event_component(dummy_event, skip_access_check=True)
    assert component['description'].endswith('\n\nZoom:\n- Main: https://example.com/j/123?pwd=token123\n'
                                             '- Overflow: https://example.com/j/456')


@pytest.mark.usefixtures('request_context')
def test_ical_export_html(zoom_plugin, dummy_event, create_meeting):
    create_meeting(dummy_event)
    data = zoom_plugin._event_metadata_postprocess('ical-export', dummy_event, {'description': 'Intro'},
                                                  html_fields={'description'})
    url = 'https://example.com/j/123?pwd=token123'
    assert data['description'].startswith('Intro\n')
    assert f'<p>Zoom: <a href="{url}">{url}</a></p>' in data['description']
