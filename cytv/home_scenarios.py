"""Owner-selected reproductions for the existing No-root Helper recorder."""
from typing import NamedTuple

from . import prompts
from .outcomes import HOME_PRESS, HOME_RESULTS, HOME_START, ask_home_result, home_result_fields
from .terminal import console


class Scenario(NamedTuple):
    label: str
    prepare: str
    action: str


SCENARIOS = {
    'usual-home': Scenario('Usual Home press', HOME_START, HOME_PRESS),
    'live-tv': Scenario('Home from Live TV', 'Tune to a live TV channel and leave it on screen.', HOME_PRESS),
    'back-exit': Scenario('Back when exiting an app', 'Launch the affected app from its tile in Clean Your TV Home and go to its exit screen.',
                          'Use short Back presses on the physical remote and confirm exit if the app asks.'),
    'after-standby': Scenario('First Home after standby',
                              'Wake the TV after its usual standby interval. Leave the first screen as it is and wait before pressing Home.',
                              HOME_PRESS),
    'background-audio': Scenario('Audio under full-screen Home', 'Play something you can hear before opening Home.',
                                 HOME_PRESS),
}

BACK_SCREENS = {
    'cytv-home': HOME_RESULTS['cytv-home'][0], 'lg-home': HOME_RESULTS['lg-home'][0],
    'live-tv': 'Live TV opened', 'no-visible-response': HOME_RESULTS['no-visible-response'][0],
    'unknown': 'Other / not checked',
}
AUDIO = {
    'continued': 'Full-screen Home appeared and the previous audio continued',
    'stopped': 'Full-screen Home appeared and the previous audio stopped',
    'no-full-screen-home': 'Full-screen Home did not appear',
    'unknown': 'Other / not checked',
}


def choice(ask, write, prompt, options, default):
    write = console(write)
    if write.frontend == 'android':
        write.heading(prompt.rsplit(' [', 1)[0])
    keys = list(options)
    for index, key in enumerate(keys, 1):
        write.option(index, options[key])
    answer = prompts.number(ask, write, prompt, 1, len(keys), default=default)
    return keys[answer - 1]


def select(ask, write):
    return choice(ask, write, 'Diagnostic scenario [1]: ',
                  {key: scenario.label for key, scenario in SCENARIOS.items()}, 1)


def observed(ask, write, scenario):
    fields = home_result_fields(None)
    if scenario == 'back-exit':
        fields['screen_after_back'] = 'unknown'
    if scenario == 'background-audio':
        fields['full_screen_audio'] = 'unknown'
    if ask is None:
        return fields
    try:
        if scenario == 'back-exit':
            fields['screen_after_back'] = choice(ask, write, 'Screen after pressing Back [5]: ', BACK_SCREENS, 5)
        else:
            destination = ask_home_result(ask, write)
            fields.update(home_result_fields(destination))
            write(HOME_RESULTS[destination][3])
            if scenario == 'background-audio' and destination is not None:
                fields['full_screen_audio'] = choice(ask, write, 'What did you see and hear? [4]: ', AUDIO, 4)
    except (EOFError, KeyboardInterrupt, StopIteration):
        pass  # The recording is still available when an observation is skipped.
    return fields
