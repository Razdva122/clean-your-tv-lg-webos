"""An empty status snapshot or a dead client is never completion evidence."""
import re


class PrivateSubmission:
    """Correlate one fresh, private Root IPK when the daemon omits client.

    An install subscription can also receive other callers' events. Neither
    stream alone, an old installer path, nor an app listing is a receipt.
    """
    APP = 'com.cleanyourtv.root.preview'
    STEPS = ((35, 'ipk parsing'), (37, 'ipk parsing'), (30, 'installed'))
    PROGRESS = {
        36: 'ipk parsing', 262: 'ipk parsing', 263: 'ipk parsing', 264: 'ipk parsing',
        32: 'app closing', 33: 'app closing', 34: 'app closing',
        11: 'installing', 12: 'installing', 13: 'installing : start', 17: 'installing : installing',
        27: 'installing : service installing', 28: 'installing : service installing',
        29: 'installing : service installing',
    }

    def __init__(self, app, path):
        if app != self.APP or not isinstance(path, str) or not re.fullmatch(
                r'/var/lib/clean-your-tv-installer/cytv-root-install-[0-9a-f]{64}/package\.ipk', path):
            raise ValueError('Invalid private submission')
        self.path = path
        self.proof = dict(protocol='private-ipk-v1', ack=None, request=[], monitor=[])

    def feed(self, channel, event):
        if not isinstance(event, dict):
            raise ValueError('Malformed installer response')
        if channel == 'request' and self.proof['ack'] is None:
            if (set(event) != {'returnValue','subscribed'} or
                    event['returnValue'] is not True or event['subscribed'] is not True):
                raise ValueError('Missing install subscription')
            self.proof['ack'] = event
            return
        events = self.proof[channel]
        d = event.get('details')
        code = event.get('statusValue')
        if (len(events) == len(self.STEPS) or not isinstance(d, dict)
                or type(code) is not int or event.get('id') != self.APP
                or event.get('returnValue', True) is not True or 'errorCode' in event
                or 'errorCode' in d or 'client' in d or d.get('ipkFile') != self.path
                or d.get('packageId') != ('' if code in (35, 36) else self.APP)):
            raise ValueError('Unbound installer event')
        if code in (35, 37, 30):
            if (code, d.get('state')) != self.STEPS[len(events)]:
                raise ValueError('Unexpected installer transition')
            events.append(event)
        elif (not events or (len(events) == 1) != (code == 36)
              or code not in self.PROGRESS or d.get('state') != self.PROGRESS[code]):
            raise ValueError('Unexpected installer progress')

    def matched(self, count):
        return (len(self.proof['monitor']) >= count
                and self.proof['monitor'][:count] == self.proof['request'][:count])

    @classmethod
    def verified(cls, result, app):
        try:
            saved = result['submission']
            if (not isinstance(saved, dict) or result.get('disconnected') is not False
                    or not isinstance(result.get('event'), dict)):
                return False
            pair = cls(app, result['event']['details']['ipkFile'])
            pair.feed('request', saved['ack'])
            for channel in ('request', 'monitor'):
                if not isinstance(saved[channel], list) or len(saved[channel]) != 3:
                    return False
                for event in saved[channel]:
                    pair.feed(channel, event)
            return (saved == pair.proof and pair.matched(3)
                    and result['acceptance'] == saved['monitor'][1]
                    and result['event'] == saved['monitor'][2])
        except (ValueError, KeyError, TypeError):
            return False


class Completion:
 def __init__(self,app,package_path,client):
  self.app=app;self.package_path=package_path;self.client=client;self.complete=False
 def feed(self,event):
  if not isinstance(event,dict):return False
  d=event.get('details')
  if not isinstance(d,dict):return False
  ok=(event.get('id')==self.app and type(event.get('statusValue')) is int
      and event['statusValue']==30 and event.get('returnValue') is not False
      and 'errorCode' not in event and 'errorCode' not in d and d.get('packageId')==self.app
      and d.get('ipkFile')==self.package_path and d.get('client')==self.client)
  if ok:self.complete=True
  return ok
