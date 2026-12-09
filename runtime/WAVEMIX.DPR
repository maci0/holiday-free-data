library WaveMix;

uses SysUtils, MMSystem;

const
  SessionId = 1;
  MaxWaves = 42;
  InvalidArgument = 11;
  PlaybackFailed = 1;
  PlayAsync = 1;
  NoDefaultSound = 2;

type
  TWavePath = array[0..255] of Char;
  TPlayParams = packed record
    Size, Session, Channel: Word;
    Wave: LongInt;
    NotifyWindow: Word;
    Flags: LongInt;
    Loops: Word;
  end;
  PInfo = ^TInfo;
  TInfo = packed record
    Size: Word;
    Major, Minor: Byte;
    Date: array[0..11] of Char;
    Formats: LongInt;
  end;

var
  Paths: array[1..MaxWaves] of TWavePath;
  Open, Active: Boolean;
  Playing: Word;

function ValidSession(Session: Word): Boolean;
begin
  ValidSession := Open and (Session = SessionId);
end;

function StopPlayback(Session, Channel, FlagsHigh, FlagsLow: Word): Word; export;
begin
  StopPlayback := InvalidArgument;
  if not ValidSession(Session) then Exit;
  if Playing <> 0 then sndPlaySound(nil, 0);
  Playing := 0;
  StopPlayback := 0;
end;

function CloseChannel(Session, Channel, FlagsHigh, FlagsLow: Word): Word; export;
begin
  CloseChannel := StopPlayback(Session, Channel, FlagsHigh, FlagsLow);
end;

function Activate(Session, Enabled: Word): Word; export;
begin
  Activate := InvalidArgument;
  if not ValidSession(Session) then Exit;
  if Enabled = 0 then StopPlayback(Session, 0, 0, 1);
  Active := Enabled <> 0;
  Activate := 0;
end;

function OpenWave(Session: Word; Name: PChar; Instance, FlagsHigh, FlagsLow: Word): LongInt; export;
var
  Slot: Word;
  Path: string;
begin
  OpenWave := 0;
  if not ValidSession(Session) or (Name = nil) then Exit;
  if StrLen(Name) > 255 then Exit;
  Path := ExpandFileName(StrPas(Name));
  if not FileExists(Path) then Exit;
  for Slot := 1 to MaxWaves do
    if Paths[Slot][0] = #0 then
    begin
      StrPCopy(@Paths[Slot], Path);
      OpenWave := Slot;
      Exit;
    end;
end;

function OpenChannel(Session, Channel, FlagsHigh, FlagsLow: Word): Word; export;
begin
  if ValidSession(Session) then OpenChannel := 0
  else OpenChannel := InvalidArgument;
end;

function Play(var Params: TPlayParams): Word; export;
begin
  Play := InvalidArgument;
  if Params.Size <> SizeOf(TPlayParams) then Exit;
  if not ValidSession(Params.Session) or not Active then Exit;
  if (Params.Wave < 1) or (Params.Wave > MaxWaves) then Exit;
  if Paths[Params.Wave][0] = #0 then Exit;
  { shortcut: Win16 sndPlaySound plays one effect at a time, replace with a mixer when effects must overlap. }
  if sndPlaySound(@Paths[Params.Wave], PlayAsync or NoDefaultSound) then
  begin
    Playing := Params.Wave;
    Play := 0;
  end
  else Play := PlaybackFailed;
end;

function FreeWave(Session: Word; Wave: LongInt): Word; export;
begin
  FreeWave := InvalidArgument;
  if not ValidSession(Session) or (Wave < 1) or (Wave > MaxWaves) then Exit;
  if Playing = Wave then StopPlayback(Session, 0, 0, 1);
  Paths[Wave][0] := #0;
  FreeWave := 0;
end;

function CloseSession(Session: Word): Word; export;
begin
  CloseSession := InvalidArgument;
  if not ValidSession(Session) then Exit;
  StopPlayback(Session, 0, 0, 1);
  Open := False;
  Active := False;
  FillChar(Paths, SizeOf(Paths), 0);
  CloseSession := 0;
end;

function GetInfo(Info: PInfo): Word; export;
begin
  GetInfo := InvalidArgument;
  if Info = nil then Exit;
  if Info^.Size < SizeOf(TInfo) then Exit;
  FillChar(Info^, SizeOf(TInfo), 0);
  Info^.Size := SizeOf(TInfo);
  Info^.Major := 1;
  GetInfo := 0;
end;

function ConfigureInit(Config: Pointer): Word; export;
begin
  if Open then CloseSession(SessionId);
  Open := True;
  ConfigureInit := SessionId;
end;

exports
  Activate index 4,
  OpenWave index 5,
  OpenChannel index 6,
  Play index 7,
  StopPlayback index 8,
  CloseChannel index 9,
  FreeWave index 10,
  CloseSession index 11,
  GetInfo index 14,
  ConfigureInit index 15;

begin
end.
