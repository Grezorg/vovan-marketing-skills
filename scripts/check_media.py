#!/usr/bin/env python3
"""Проверка локального видео. Отчёт не включает путь, теги и содержимое записи."""
import argparse
import json
import math
import re
import subprocess
from pathlib import Path

FORMATS='mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,mpeg,mpegts,flv'
LIMIT='Проверены основные потоки. Смысл, стыки, синхронность и разборчивость речи проверить по записи.'


def execute(command):
    result=subprocess.run(command,capture_output=True,encoding='utf-8',errors='replace',timeout=180)
    if result.returncode:
        raise ValueError('Не удалось прочитать или декодировать видео. Проверить формат и целостность.')
    return result


def inspect(path, audio=False, seconds=None, tolerance=0.25):
    if not path.is_file():
        raise ValueError('Нужен существующий локальный видеофайл.')
    if seconds is not None and (not math.isfinite(seconds) or seconds<=0):
        raise ValueError('Указать положительную длительность в секундах.')
    if not math.isfinite(tolerance) or tolerance<0:
        raise ValueError('Нужен неотрицательный допуск.')
    source=['-protocol_whitelist','file','-format_whitelist',FORMATS,'-i',str(path.resolve())]
    probe=execute(['ffprobe','-v','error','-of','json','-show_entries',
        'stream=index,codec_type,width,height,codec_name,duration:stream_disposition=attached_pic,default:format=duration',*source])
    streams=json.loads(probe.stdout).get('streams',[])
    def primary(kind):
        options=[s for s in streams if s['codec_type']==kind and not s.get('disposition',{}).get('attached_pic')]
        return max(options,key=lambda s:s.get('disposition',{}).get('default',0),default=None)
    video=primary('video')
    sound=primary('audio')
    if not video:
        raise ValueError('Нет видеопотока. Вложенная обложка не считается видео.')
    args=['ffmpeg','-nostdin','-hide_banner','-nostats','-xerror','-progress','pipe:1',*source,
          '-map',f"0:{video['index']}"]
    if sound:
        args+=['-map',f"0:{sound['index']}",'-af','volumedetect']
    decode=execute([*args,'-f','null','-'])
    progress=dict(line.split('=',1) for line in decode.stdout.splitlines() if '=' in line)
    frames=int(progress.get('frame',0))
    if not frames or progress.get('progress')!='end':
        raise ValueError('Декодирование видео не подтверждено.')
    errors=[]
    duration=video.get('duration')
    duration=float(duration) if duration not in (None,'N/A') else None
    if duration is not None and (not math.isfinite(duration) or duration<=0):
        duration=None
    if seconds is not None:
        if duration is None:
            errors.append('Длительность видеопотока неизвестна.')
        elif abs(duration-seconds)>tolerance:
            errors.append('Длительность видеопотока вне заданного допуска.')
    peak=re.search(r'max_volume:\s*(-?(?:\d+(?:\.\d+)?|inf)) dB',decode.stderr)
    level=float(peak.group(1)) if peak else None
    if audio:
        if not sound:errors.append('Нет звуковой дорожки.')
        elif level is None:errors.append('Наличие сигнала не подтверждено.')
        elif level<=-90:errors.append('Вся дорожка тише порога −90 дБ или содержит тишину.')
    return dict(status='ошибка' if errors else 'пройдено',errors=errors,frames=frames,
        video_seconds=duration,encoded_size=[video['width'],video['height']],codec=video['codec_name'],
        audio_stream=bool(sound),peak_db=level if level is not None and math.isfinite(level) else None,
        audio_required=audio,limits=LIMIT)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=Path)
    parser.add_argument('--require-audio',action='store_true',help='Проверить присутствие звукового сигнала')
    parser.add_argument('--seconds',type=float,help='Ожидаемая длительность видеопотока')
    parser.add_argument('--tolerance',type=float,default=0.25,help='Допуск в секундах')
    a=parser.parse_args()
    try:
        report=inspect(a.file,a.require_audio,a.seconds,a.tolerance)
    except FileNotFoundError:
        report=dict(status='не проверено',errors=['Нужны ffprobe и ffmpeg.'])
    except subprocess.TimeoutExpired:
        report=dict(status='не проверено',errors=['Превышено время проверки.'])
    except (OSError,ValueError,KeyError) as error:
        report=dict(status='ошибка',errors=[str(error) if type(error) is ValueError else 'Не удалось прочитать видео или параметры.'])
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise SystemExit(0 if report['status']=='пройдено' else 1)
