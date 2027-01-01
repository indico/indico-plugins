# This file is part of the Indico plugins.
# Copyright (C) 2020 - 2027 CERN and ENEA
#
# The Indico plugins are free software; you can redistribute
# them and/or modify them under the terms of the MIT License;
# see the LICENSE file for more details.

from flask import session
from flask_pluginengine import current_plugin
from markupsafe import escape
from wtforms.fields import BooleanField, StringField
from wtforms.fields.simple import TextAreaField
from wtforms.validators import DataRequired, Length, ValidationError

from indico.modules.vc.forms import VCRoomAttachFormBase, VCRoomFormBase
from indico.util.date_time import now_utc
from indico.util.string import is_valid_mail, natural_sort_key
from indico.util.user import principal_from_identifier
from indico.web.forms.base import generated_data
from indico.web.forms.fields import (IndicoRadioField, IndicoSelectMultipleCheckboxField, MultipleItemsField,
                                     PrincipalField, PrincipalListField)
from indico.web.forms.util import inject_validators
from indico.web.forms.validators import HiddenUnless, IndicoRegexp
from indico.web.forms.widgets import SwitchWidget

from indico_vc_zoom import _
from indico_vc_zoom.util import find_enterprise_email


# Default Zoom-enabled languages for interpretation
# See: https://developers.zoom.us/docs/api/meetings/#tag/meetings/post/users/{userId}/meetings
INTERPRETER_LANGUAGE_CHOICES = {
    'English': _('English'),
    'Chinese': _('Chinese'),
    'Japanese': _('Japanese'),
    'German': _('German'),
    'French': _('French'),
    'Russian': _('Russian'),
    'Portuguese': _('Portuguese'),
    'Spanish': _('Spanish'),
    'Korean': _('Korean'),
}


class VCRoomAttachForm(VCRoomAttachFormBase):
    password_visibility = IndicoRadioField(_('Passcode visibility'),
                                           description=_("Who should be able to know this meeting's passcode"),
                                           orientation='horizontal',
                                           choices=[
                                               ('everyone', _('Everyone')),
                                               ('logged_in', _('Logged-in users')),
                                               ('registered', _('Registered participants')),
                                               ('no_one', _('No one'))])


class VCRoomForm(VCRoomFormBase):
    """Contains all information concerning a Zoom booking."""

    advanced_fields = [
        'mute_audio',
        'mute_host_video',
        'mute_participant_video',
        *VCRoomFormBase.advanced_fields,
        'language_interpretation',
        'interpreters',
    ]

    skip_fields = set(advanced_fields) | VCRoomFormBase.conditional_fields

    # Override the core 60-char cap: Zoom's meeting/webinar `topic` accepts up to 200.
    name = StringField(_('Name'), [DataRequired(), Length(min=3, max=200)],
                       description=_('The name of the Zoom meeting.'))

    meeting_type = IndicoRadioField(_('Meeting Type'),
                                    description=_('The type of Zoom meeting to be created'),
                                    orientation='horizontal',
                                    choices=[
                                        ('regular', _('Regular Meeting')),
                                        ('webinar', _('Webinar'))])

    host_choice = IndicoRadioField(_('Meeting Host'), [DataRequired()],
                                   choices=[('myself', _('Myself')), ('someone_else', _('Someone else'))])

    host_user = PrincipalField(_('User'),
                               [HiddenUnless('host_choice', 'someone_else'), DataRequired()])

    alternative_host_users = PrincipalListField(_('Alternative hosts'),
                                                description=_('These users can start the meeting in the absence of '
                                                              'the host. They need a Zoom account as well.'))

    password = StringField(_('Passcode'),
                           [DataRequired(), IndicoRegexp(r'^\d{8,10}$')],
                           render_kw={'maxlength': 10},
                           description=_('Meeting passcode (8-10 digits)'))

    password_visibility = IndicoRadioField(_('Passcode visibility'),
                                           description=_("Who should be able to know this meeting's passcode"),
                                           orientation='horizontal',
                                           choices=[
                                               ('everyone', _('Everyone')),
                                               ('logged_in', _('Logged-in users')),
                                               ('registered', _('Registered participants')),
                                               ('no_one', _('No one'))])

    mute_audio = BooleanField(_('Mute audio'),
                              widget=SwitchWidget(),
                              description=_('Participants will join the meeting muted by default '))

    mute_host_video = BooleanField(_('Mute video (host)'),
                                   widget=SwitchWidget(),
                                   description=_('The host will join the meeting with video disabled'))

    mute_participant_video = BooleanField(_('Mute video (participants)'),
                                          widget=SwitchWidget(),
                                          description=_('Participants will join the meeting with video disabled'))

    waiting_room = BooleanField(_('Waiting room'),
                                widget=SwitchWidget(),
                                description=_('Participants may be kept in a waiting room by the host'))

    auto_register = BooleanField(_('Automatic registration'),
                                 widget=SwitchWidget(),
                                 description=_('Automatically register Indico registrants in this Zoom '
                                               'meeting/webinar. Consider setting "Passcode visibility" '
                                               'to "No one" so participants only receive their '
                                               'personalized join link'))

    auto_checkin = BooleanField(_('Automatic check-in'),
                                   [HiddenUnless('auto_register')],
                                   widget=SwitchWidget(),
                                   description=_('Automatically check in registrants when they join this '
                                                 'Zoom meeting/webinar'))

    registration_forms = IndicoSelectMultipleCheckboxField(
        _('Registration forms'),
        [HiddenUnless('auto_register', preserve_data=True),
         DataRequired(_('Select at least one registration form.'))],
        coerce=int,
        description=_('Only registrants of the selected forms are added to this Zoom meeting/webinar'))

    description = TextAreaField(_('Description'), description=_('Optional description for this meeting'))

    language_interpretation = BooleanField(_('Language interpretation'), widget=SwitchWidget(),
                                           description=_('Enable interpretation for this meeting'))

    interpreters = MultipleItemsField(
        _('Interpreters'),
        [HiddenUnless('language_interpretation')],
        fields=[
            {'id': 'email', 'caption': _('Email'), 'type': 'text', 'required': True},
            {
                'id': 'src_lang',
                'caption': _('Source Language'),
                'type': 'select',
                'required': True,
            },
            {
                'id': 'target_lang',
                'caption': _('Target Language'),
                'type': 'select',
                'required': True,
            },
        ],
        choices={
            'src_lang': INTERPRETER_LANGUAGE_CHOICES,
            'target_lang': INTERPRETER_LANGUAGE_CHOICES,
        },
    )

    def __init__(self, *args, **kwargs):
        defaults = kwargs['obj']
        if defaults.host_user is None and defaults.host is not None:
            host = principal_from_identifier(defaults.host, require_user_token=False)
            defaults.host_choice = 'myself' if host == session.user else 'someone_else'
            defaults.host_user = None if host == session.user else host

        if defaults.alternative_host_users is None:
            defaults.alternative_host_users = {principal_from_identifier(ident, require_user_token=False)
                                               for ident in (defaults.alternative_hosts or [])
                                               if ident != defaults.host}

        allow_webinars = current_plugin.settings.get('allow_webinars')

        if allow_webinars:
            for field_name in ('mute_audio', 'mute_participant_video', 'waiting_room'):
                inject_validators(self, field_name, [HiddenUnless('meeting_type', 'regular')])

        super().__init__(*args, **kwargs)

        if not allow_webinars:
            del self.meeting_type

        if not current_plugin.settings.get('allow_auto_register'):
            del self.auto_register
            del self.auto_checkin
            del self.registration_forms
        else:
            self._setup_registration_forms()

        self._auto_register_locked = False
        if getattr(self, 'auto_register', None) is not None and self._is_link_target_in_past():
            self._auto_register_locked = True
            self.auto_register.render_kw = {'disabled': True}
            self.auto_register.description = _(
                'Automatic registration cannot be changed once the event has started. '
                'Zoom does not honor registration changes on meetings without a future '
                'start time.'
            )

        if not current_plugin.settings.get('allow_language_interpretation'):
            del self.language_interpretation
            del self.interpreters

    def _setup_registration_forms(self):
        regforms = sorted(self.event.registration_forms, key=lambda rf: natural_sort_key(rf.title))
        if not regforms:
            del self.registration_forms
            return
        selection = self.registration_forms.data
        self.registration_forms.choices = [(rf.id, rf.title) for rf in regforms]
        if not self.is_submitted() and not selection:
            self.registration_forms.data = [rf.id for rf in regforms]

    def _other_event_regform_ids(self):
        if self.vc_room is None or not (stored := set(self.vc_room.data.get('registration_forms') or ())):
            return set()
        return stored & {rf.id
                         for assoc in self.vc_room.events
                         if assoc.event != self.event
                         for rf in assoc.event.registration_forms}

    def _is_link_target_in_past(self):
        """Return True if the form's link target is in the past.

        Falls back to the event start_dt for new rooms where no link target is bound
        yet. Zoom creates type=3/6/9 meetings when scheduling args are missing and
        silently drops approval_type on those, so the auto_register toggle must be
        treated as immutable in that case.
        """
        link_object = None
        if self.vc_room is not None and self.vc_room.events:
            link_object = self.vc_room.events[0].link_object
        target = link_object if link_object is not None else self.event
        return target.start_dt is None or target.start_dt < now_utc()

    def validate_auto_register(self, field):
        if self._auto_register_locked:
            # The toggle is disabled in the UI for past/unscheduled targets, so an empty
            # submission must not flip the persisted value. Restore the current state.
            if self.vc_room is not None:
                field.data = self.vc_room.data.get('auto_register', False)
            else:
                field.data = False

    def validate_host_choice(self, field):
        if field.data == 'myself':
            self._check_zoom_user(session.user)

    def validate_host_user(self, field):
        if self.host_choice.data == 'someone_else':
            self._check_zoom_user(field.data)

    def validate_alternative_host_users(self, field):
        users = field.data or ()
        # unlike the host field, this one holds several users, so the error has to name them
        if invalid := sorted(user.full_name for user in users if find_enterprise_email(user) is None):
            raise ValidationError(_('No Zoom account: {}').format(escape(', '.join(invalid))))
        if any(user.persistent_identifier == self.host.data for user in users):
            raise ValidationError(_('The meeting host cannot be an alternative host'))

    def validate_interpreters(self, field):
        items = field.serialized_data or field.data or []
        for item in items:
            email = (item.get('email') or '').strip()
            src_lang = (item.get('src_lang') or '').strip()
            target_lang = (item.get('target_lang') or '').strip()
            if not is_valid_mail(email, multi=False):
                raise ValidationError(_('Invalid email address'))
            if src_lang == target_lang:
                raise ValidationError(_('Source and target languages must be different.'))

    def post_validate(self):
        field = getattr(self, 'registration_forms', None)
        if field is not None and field.data:
            # the widget only offers this event's forms, so a meeting shared with another
            # event would lose that event's selection on save
            field.data = sorted(set(field.data) | self._other_event_regform_ids())

    def _check_zoom_user(self, user):
        if find_enterprise_email(user) is None:
            raise ValidationError(_('This user has no Zoom account'))

    def validate_name(self, field):
        # Duplicate names are fine on Zoom
        pass

    @generated_data
    def host(self):
        if self.host_choice is None:
            # the user may not pick a host: keep the current one or default to the user themselves
            if self.vc_room is not None and self.vc_room.data.get('host'):
                return self.vc_room.data['host']
            return session.user.persistent_identifier
        elif self.host_choice.data == 'myself':
            return session.user.persistent_identifier
        else:
            return self.host_user.data.persistent_identifier if self.host_user.data else None

    @generated_data
    def alternative_hosts(self):
        return sorted(u.persistent_identifier for u in (self.alternative_host_users.data or ()))
