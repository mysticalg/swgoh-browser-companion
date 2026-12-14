"""Replace held Episode status with the complete native dynamic record.

0.41.1 SagaInterceptor.HandleEpisodeStatusUpdate (RVA 0x1AB85D0) passes
EpisodeStatus through EpisodeStatusDO.Factory.Get (0x1ABDCA0), then calls
EpisodeDomainController.SetCurrentEpisodeStatus (0x1A94A60). The factory
allocates a new object and copies all scalars and all three collections;
the setter replaces the current object. Omitted protobuf defaults and empty
collections therefore clear prior values, rather than retaining them.

Tags are ProtoOutput/Protos/EpisodeStatus.cs; InitialDataResponse tag 83.
Keep the exact accepted record, including packed reward IDs and field order.
"""
from protocol import decode,first


def apply(initial,raw):
 if not isinstance(raw,bytes):raise ValueError('Invalid Episode status record')
 status=decode(raw)
 if set(status)-set(range(1,10)):raise ValueError('Unsupported Episode status fields')
 for tag,values in status.items():
  if tag not in (3,6,8) and len(values)!=1:raise ValueError('Ambiguous Episode status field')
  if tag in (1,8):
   for value in values:
    if not isinstance(value,bytes):raise ValueError('Invalid Episode status text')
    value.decode('utf8')
  elif tag in (3,6):
   # Shared strict protobuf int32 decoder admits both packed and unpacked IDs.
   from smart_snapshot import repeated_int32
   if any(value<0 for value in repeated_int32(values)):raise ValueError('Invalid Episode reward ID')
  elif tag in (2,7):
   if any(type(value) is not int or not 0<=value<2**31 for value in values):raise ValueError('Invalid Episode status counter')
  elif tag in (4,5,9):
   if any(type(value) is not int or value not in (0,1) for value in values):raise ValueError('Invalid Episode status flag or block type')
 # The native factory returns null for an absent/empty ID; the setter clears
 # CurrentEpisodeStatusDO in that case. Validate the whole record first.
 if not first(status,1,b''):initial.pop(83,None)
 else:initial[83]=[raw]
