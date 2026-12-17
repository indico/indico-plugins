# This file is part of the Indico plugins.
# Copyright (C) 2002 - 2026 CERN
#
# The Indico plugins are free software; you can redistribute
# them and/or modify them under the terms of the MIT License;
# see the LICENSE file for more details.

from wtforms import BooleanField, IntegerField, StringField
from wtforms.validators import NumberRange, Optional, ValidationError

from indico.web.forms.base import IndicoForm
from indico.web.forms.fields import IndicoPasswordField
from indico.web.forms.widgets import SwitchWidget

from indico_piwik import _


class SettingsForm(IndicoForm):
    enabled = BooleanField(_('Track global visits'), widget=SwitchWidget())
    enabled_for_events = BooleanField(_('Track events'), widget=SwitchWidget())
    cache_enabled = BooleanField(_('Cache results'), widget=SwitchWidget())
    server_url = StringField(_('Piwik server URL'))
    server_api_url = StringField(_('Piwik API server URL'))
    server_token = IndicoPasswordField(_('Piwik API token'),
                                       toggle=True,
                                       description=_('Token to access the API. Do not share it!'))
    site_id_general = StringField(_('Global statistics ID'),
                                  description=_('Piwik site ID for global statistics'))
    site_id_events = StringField(_('Event statistics ID'),
                                 description=_('Piwik site ID for event statistics'))
    cache_ttl = IntegerField(_('Result cache TTL (seconds)'),
                             description=_('How long event reports are kept cached'))
    use_only_server_url = BooleanField(_('Use Piwik server URL for all requests'))
    dimension_id_event = IntegerField(_('Event custom dimension ID'), [Optional(), NumberRange(min=1)],
                                      description=_('ID of the action-scope custom dimension used to track the '
                                                    'event ID. Leave empty to use the legacy custom variables '
                                                    'instead (requires the CustomVariables plugin in Matomo).'))
    dimension_id_contrib = IntegerField(_('Contribution custom dimension ID'), [Optional(), NumberRange(min=1)],
                                        description=_('ID of the action-scope custom dimension used to track the '
                                                      'contribution ID. Only used if the event custom dimension '
                                                      'ID is set.'))

    def validate_site_id_events(self, field):
        if self.site_id_general is not None and field is not None and self.site_id_general.data == field.data:
            raise ValidationError(_("Event statistics can't use the same Piwik site as global statistics"))

    def validate_dimension_id_contrib(self, field):
        if field.data is not None and field.data == self.dimension_id_event.data:
            raise ValidationError(_('Events and contributions must use different custom dimensions'))
