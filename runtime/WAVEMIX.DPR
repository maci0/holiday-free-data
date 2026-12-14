library WaveMix;

uses SysUtils, {$IFDEF WIN32}Windows, {$ELSE}WinTypes, WinProcs, {$ENDIF}MMSystem;

const
  SessionId = 1;
  MaxWaves = 42;
  InvalidArgument = 11;
  PlaybackFailed = 1;
  VoiceCount = 4;
  BufferCount = 2;
  BufferSamples = 1024;
  OutputRate = 22050;
  DefaultWaveDevice = {$IFDEF WIN32}WAVE_MAPPER{$ELSE}$FFFF{$ENDIF};
  UseLruChannel = 2;
  AllChannels = 1;
  MixerWindowClass: PChar = 'HolidayPcmMixer';

type
  TWaveSource = record
    Path: array[0..255] of Char;
    DataOffset, Length: LongInt;
    RepeatSample: Word;
  end;
  TVoice = record
    Source: Word;
    FileHandle: Integer;
    Position: LongInt;
    Started: LongInt;
    Loops: Word;
  end;
  TBuffer = record
    Header: TWaveHdr;
    Samples: array[0..BufferSamples - 1] of SmallInt;
    Prepared: Boolean;
  end;
  TChunkName = array[0..3] of Char;
  TChunk = packed record
    Name: TChunkName;
    Size: LongInt;
  end;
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
  Sources: array[1..MaxWaves] of TWaveSource;
  Voices: array[0..VoiceCount - 1] of TVoice;
  Buffers: array[0..BufferCount - 1] of TBuffer;
  Open, Active: Boolean;
  Output: HWaveOut;
  OutputWindow: HWnd;
  Serial: LongInt;

function ReadWaveHeader(Handle: Integer; var Source: TWaveSource): Boolean;
var
  Chunk: TChunk;
  WaveName: TChunkName;
  Format: TPCMWaveFormat;
  Limit, Position, Next: LongInt;
  HaveFormat: Boolean;
begin
  ReadWaveHeader := False;
  Limit := FileSeek(Handle, 0, 2);
  if FileSeek(Handle, 0, 0) <> 0 then Exit;
  if FileRead(Handle, Chunk, SizeOf(Chunk)) <> SizeOf(Chunk) then Exit;
  if (Chunk.Name <> 'RIFF') or (Chunk.Size < 4) or (Chunk.Size > Limit - 8) then Exit;
  Limit := Chunk.Size + 8;
  if FileRead(Handle, WaveName, SizeOf(WaveName)) <> SizeOf(WaveName) then Exit;
  if WaveName <> 'WAVE' then Exit;
  Position := 12;
  HaveFormat := False;
  while Position <= Limit - SizeOf(Chunk) do
  begin
    if FileSeek(Handle, Position, 0) <> Position then Exit;
    if FileRead(Handle, Chunk, SizeOf(Chunk)) <> SizeOf(Chunk) then Exit;
    Inc(Position, SizeOf(Chunk));
    if (Chunk.Size < 0) or (Chunk.Size > Limit - Position) then Exit;
    Next := Position + Chunk.Size + (Chunk.Size and 1);
    if Chunk.Name = 'fmt ' then
    begin
      if Chunk.Size < SizeOf(Format) then Exit;
      if FileRead(Handle, Format, SizeOf(Format)) <> SizeOf(Format) then Exit;
      if (Format.WF.wFormatTag <> WAVE_FORMAT_PCM) or (Format.WF.nChannels <> 1)
        or (Format.wBitsPerSample <> 8) or (Format.WF.nBlockAlign <> 1) then Exit;
      case Format.WF.nSamplesPerSec of
        11025: Source.RepeatSample := 2;
        22050: Source.RepeatSample := 1;
      else
        Exit;
      end;
      HaveFormat := True;
    end;
    if Chunk.Name = 'data' then
    begin
      if not HaveFormat then Exit;
      if (Chunk.Size = 0) or (Chunk.Size > MaxLongInt div Source.RepeatSample) then Exit;
      Source.DataOffset := Position;
      Source.Length := Chunk.Size;
      ReadWaveHeader := True;
      Exit;
    end;
    Position := Next;
  end;
end;

procedure ReleaseVoice(var Voice: TVoice);
begin
  if Voice.Source = 0 then Exit;
  FileClose(Voice.FileHandle);
  Voice.Source := 0;
end;

procedure CloseOutput;
var
  I: Integer;
begin
  if Output = 0 then Exit;
  waveOutReset(Output);
  for I := 0 to BufferCount - 1 do
    if Buffers[I].Prepared then
      waveOutUnprepareHeader(Output, @Buffers[I].Header, SizeOf(TWaveHdr));
  waveOutClose(Output);
  Output := 0;
  FillChar(Buffers, SizeOf(Buffers), 0);
end;

function Mix(var Buffer: TBuffer): Word;
var
  Mixed: array[0..BufferSamples - 1] of Integer;
  Input: array[0..BufferSamples - 1] of Byte;
  I, J, Phase, Repeated: Integer;
  Count, BytesToRead, Frames: Word;
  First, Remaining, Offset: LongInt;
begin
  FillChar(Mixed, SizeOf(Mixed), 0);
  Frames := 0;
  for I := 0 to VoiceCount - 1 do
    with Voices[I] do
      if Source <> 0 then
      begin
        Count := 0;
        Repeated := Sources[Source].RepeatSample;
        while (Source <> 0) and (Count < BufferSamples) do
        begin
          Remaining := Sources[Source].Length * Repeated - Position;
          if Remaining > BufferSamples - Count then Remaining := BufferSamples - Count;
          First := Position div Repeated;
          Phase := Position mod Repeated;
          Offset := Sources[Source].DataOffset + First;
          BytesToRead := (Position + Remaining - 1) div Repeated - First + 1;
          if (FileSeek(FileHandle, Offset, 0) <> Offset)
            or (FileRead(FileHandle, Input, BytesToRead) <> BytesToRead) then ReleaseVoice(Voices[I])
          else
          begin
            for J := 0 to Integer(Remaining) - 1 do
              Inc(Mixed[Count + J], Integer(Input[(Phase + J) div Repeated]) - 128);
            Inc(Position, Remaining);
            Inc(Count, Remaining);
            if Position = Sources[Source].Length * Repeated then
              if Loops = 0 then ReleaseVoice(Voices[I])
              else
              begin
                Dec(Loops);
                Position := 0;
              end;
          end;
        end;
        if Count > Frames then Frames := Count;
      end;
  for J := 0 to Integer(Frames) - 1 do
    if Mixed[J] > 127 then Buffer.Samples[J] := 32767
    else if Mixed[J] < -128 then Buffer.Samples[J] := -32768
    else Buffer.Samples[J] := Mixed[J] * 256;
  Mix := Frames;
end;

function Pump: Boolean;
var
  I: Integer;
  Count: Word;
  Pending: Boolean;
begin
  Pump := False;
  if Output = 0 then Exit;
  Pending := False;
  for I := 0 to BufferCount - 1 do
    with Buffers[I] do
      if Header.dwFlags and WHDR_INQUEUE <> 0 then Pending := True
      else
      begin
        Count := Mix(Buffers[I]);
        if Count <> 0 then
        begin
          Header.dwBufferLength := Count * SizeOf(SmallInt);
          if waveOutWrite(Output, @Header, SizeOf(Header)) <> 0 then Exit;
          Pending := True;
        end;
      end;
  if not Pending then CloseOutput;
  Pump := True;
end;

procedure ResetPlayback;
var
  I: Integer;
begin
  CloseOutput;
  for I := 0 to VoiceCount - 1 do ReleaseVoice(Voices[I]);
end;

{$IFDEF WIN32}
function MixerWindowProc(Window: HWND; Message: UINT; WParam: WPARAM; LParam: LPARAM): LRESULT; stdcall;
{$ELSE}
function MixerWindowProc(Window: HWnd; Message, WParam: Word; LParam: LongInt): LongInt; export;
{$ENDIF}
begin
  if Message = MM_WOM_DONE then
  begin
    if (Output <> 0) and (WParam = Output) then
      if not Pump then ResetPlayback;
    MixerWindowProc := 0;
  end
  else MixerWindowProc := DefWindowProc(Window, Message, WParam, LParam);
end;

function OpenOutput: Boolean;
var
  WindowClass: TWndClass;
  Format: TPCMWaveFormat;
  I: Integer;
begin
  OpenOutput := False;
  if OutputWindow = 0 then
  begin
    FillChar(WindowClass, SizeOf(WindowClass), 0);
    WindowClass.lpfnWndProc := @MixerWindowProc;
    WindowClass.hInstance := HInstance;
    WindowClass.lpszClassName := MixerWindowClass;
    if {$IFDEF WIN32}RegisterClass(WindowClass) = 0{$ELSE}not RegisterClass(WindowClass){$ENDIF} then Exit;
    OutputWindow := CreateWindow(MixerWindowClass, nil, 0, 0, 0, 0, 0, 0, 0, HInstance, nil);
    if OutputWindow = 0 then
    begin
      UnregisterClass(MixerWindowClass, HInstance);
      Exit;
    end;
  end;
  Format.WF.wFormatTag := WAVE_FORMAT_PCM;
  Format.WF.nChannels := 1;
  Format.WF.nSamplesPerSec := OutputRate;
  Format.WF.nAvgBytesPerSec := LongInt(OutputRate) * SizeOf(SmallInt);
  Format.WF.nBlockAlign := SizeOf(SmallInt);
  Format.wBitsPerSample := 16;
  if waveOutOpen(@Output, DefaultWaveDevice, @Format, OutputWindow, 0, CALLBACK_WINDOW) <> 0 then
  begin
    Output := 0;
    Exit;
  end;
  for I := 0 to BufferCount - 1 do
    with Buffers[I] do
    begin
      Header.lpData := @Samples;
      Header.dwBufferLength := SizeOf(Samples);
      if waveOutPrepareHeader(Output, @Header, SizeOf(Header)) <> 0 then
      begin
        CloseOutput;
        Exit;
      end;
      Prepared := True;
    end;
  OpenOutput := True;
end;

function ValidSession(Session: Word): Boolean;
begin
  ValidSession := Open and (Session = SessionId);
end;

function StopPlayback(Session, Channel, FlagsHigh, FlagsLow: Word): Word; export;
begin
  StopPlayback := InvalidArgument;
  if not ValidSession(Session) then Exit;
  if FlagsLow and AllChannels <> 0 then ResetPlayback
  else
  begin
    if Channel >= VoiceCount then Exit;
    ReleaseVoice(Voices[Channel]);
  end;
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
  Handle: Integer;
  Path: string;
begin
  OpenWave := 0;
  if not ValidSession(Session) or (Name = nil) then Exit;
  if StrLen(Name) > 255 then Exit;
  for Slot := 1 to MaxWaves do
    if Sources[Slot].Path[0] = #0 then
    begin
      Path := ExpandFileName(StrPas(Name));
      Handle := FileOpen(Path, fmOpenRead or fmShareDenyNone);
      if Handle >= 0 then
      begin
        if ReadWaveHeader(Handle, Sources[Slot]) then
        begin
          StrPCopy(@Sources[Slot].Path, Path);
          OpenWave := Slot;
        end;
        FileClose(Handle);
      end;
      Exit;
    end;
end;

function OpenChannel(Session, Channel, FlagsHigh, FlagsLow: Word): Word; export;
begin
  if ValidSession(Session) then OpenChannel := 0
  else OpenChannel := InvalidArgument;
end;

function Play(var Params: TPlayParams): Word; export;
var
  Slot, I, Handle: Integer;
begin
  Play := InvalidArgument;
  if Params.Size <> SizeOf(TPlayParams) then Exit;
  if not ValidSession(Params.Session) or not Active then Exit;
  if (Params.Wave < 1) or (Params.Wave > MaxWaves) then Exit;
  if Sources[Params.Wave].Path[0] = #0 then Exit;
  if Params.Flags and UseLruChannel <> 0 then
  begin
    Slot := 0;
    for I := 0 to VoiceCount - 1 do
      if Voices[I].Source = 0 then
      begin
        Slot := I;
        Break;
      end
      else if Voices[I].Started < Voices[Slot].Started then Slot := I;
  end
  else
  begin
    if Params.Channel >= VoiceCount then Exit;
    Slot := Params.Channel;
  end;
  Play := PlaybackFailed;
  Handle := FileOpen(StrPas(@Sources[Params.Wave].Path), fmOpenRead or fmShareDenyNone);
  if Handle < 0 then Exit;
  if Output = 0 then
    if not OpenOutput then
    begin
      FileClose(Handle);
      Exit;
    end;
  ReleaseVoice(Voices[Slot]);
  Inc(Serial);
  with Voices[Slot] do
  begin
    Source := Params.Wave;
    FileHandle := Handle;
    Position := 0;
    Started := Serial;
    Loops := Params.Loops;
  end;
  if Pump then Play := 0
  else ResetPlayback;
end;

function FreeWave(Session: Word; Wave: LongInt): Word; export;
var
  I: Integer;
begin
  FreeWave := InvalidArgument;
  if not ValidSession(Session) or (Wave < 1) or (Wave > MaxWaves) then Exit;
  for I := 0 to VoiceCount - 1 do
    if Voices[I].Source = Wave then ReleaseVoice(Voices[I]);
  Sources[Wave].Path[0] := #0;
  FreeWave := 0;
end;

function CloseSession(Session: Word): Word; export;
begin
  CloseSession := InvalidArgument;
  if not ValidSession(Session) then Exit;
  ResetPlayback;
  if OutputWindow <> 0 then
  begin
    DestroyWindow(OutputWindow);
    OutputWindow := 0;
    UnregisterClass(MixerWindowClass, HInstance);
  end;
  Serial := 0;
  Open := False;
  Active := False;
  FillChar(Sources, SizeOf(Sources), 0);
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
