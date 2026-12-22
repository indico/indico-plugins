# This file is part of the Indico plugins.
# Copyright (C) 2020 - 2026 CERN and ENEA
#
# The Indico plugins are free software; you can redistribute
# them and/or modify them under the terms of the MIT License;
# see the LICENSE file for more details.

import pytest

from indico.modules.events.ical import generate_event_component
from indico.modules.vc.models.vc_rooms import VCRoomStatus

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


def _export(test_client, event, *, token=None, category=False):
    path = f'categ/{event.category_id}' if category else f'event/{event.id}'
    headers = {'Authorization': f'Bearer {token._plaintext_token}'} if token else {}
    response = test_client.get(f'/export/{path}.json', headers=headers)
    assert response.status_code == 200
    [result] = response.json['results']
    return result


@pytest.mark.parametrize('category', (False, True))
def test_api_multiple_meetings(test_client, dummy_event, create_meeting, category):
    dummy_event.description = 'Intro'
    create_meeting(dummy_event)
    create_meeting(dummy_event, 'Overflow', 456, 'no_one')
    result = _export(test_client, dummy_event, category=category)
    assert result['description'] == 'Intro'
    assert result['zoom_meetings'] == [
        {
            'name': 'Main',
            'meeting_id': '123',
            'join_url': 'https://example.com/j/123?pwd=token123',
            'passcode': 'code123',
        },
        {
            'name': 'Overflow',
            'meeting_id': '456',
            'join_url': 'https://example.com/j/456',
        },
    ]


def test_api_no_meetings(test_client, dummy_event):
    assert 'zoom_meetings' not in _export(test_client, dummy_event)


def test_api_no_visible_meetings(test_client, dummy_event, dummy_contribution, dummy_session_block, create_meeting):
    create_meeting(dummy_event).show = False
    create_meeting(dummy_event).vc_room.type = 'dummy'
    create_meeting(dummy_event).vc_room.status = VCRoomStatus.deleted
    create_meeting(dummy_contribution)
    create_meeting(dummy_session_block)
    assert 'zoom_meetings' not in _export(test_client, dummy_event)


def test_api_logged_in(test_client, dummy_event, create_meeting, dummy_personal_token):
    create_meeting(dummy_event, visibility='logged_in')
    create_meeting(dummy_event, 'Restricted', 456, 'registered')
    dummy_personal_token.scopes = ['read:legacy_api']
    result = _export(test_client, dummy_event, token=dummy_personal_token)
    [meeting] = result['zoom_meetings']
    assert meeting['passcode'] == 'code123'
    assert 'zoom_meetings' not in _export(test_client, dummy_event)


def test_api_passcode_without_one_click_join(test_client, dummy_event, create_meeting):
    room = create_meeting(dummy_event).vc_room
    url = 'https://example.com/j/123'
    room.data = {**room.data, **get_url_data_args(url)}
    [meeting] = _export(test_client, dummy_event)['zoom_meetings']
    assert meeting['join_url'] == url
    assert meeting['passcode'] == 'code123'


def test_api_manager(test_client, dummy_event, create_meeting, dummy_personal_token, dummy_user):
    dummy_event.update_principal(dummy_user, full_access=True)
    create_meeting(dummy_event, visibility='no_one')
    result = _export(test_client, dummy_event, token=dummy_personal_token)
    assert result['zoom_meetings'][0]['passcode'] == 'code123'


@pytest.mark.usefixtures('smtp')
def test_api_registered_user(test_client, reg_form, dummy_personal_token, dummy_user, create_meeting,
                             make_complete_registration, zoom_plugin, zoom_api_registrants):
    event = reg_form.event
    make_complete_registration(reg_form, dummy_user.email, 'Guinea', 'Pig')
    zoom_plugin.settings.set('allow_auto_register', True)
    room = create_meeting(event, visibility='registered').vc_room
    room.data = {**room.data, 'auto_register': True}
    zoom_api_registrants['list_meeting_registrants'].return_value = {
        'registrants': [{'email': dummy_user.email, 'join_url': 'https://example.com/personal'}]
    }
    result = _export(test_client, event, token=dummy_personal_token)
    assert result['zoom_meetings'][0]['join_url'] == 'https://example.com/personal'
    assert 'zoom_meetings' not in _export(test_client, event)
