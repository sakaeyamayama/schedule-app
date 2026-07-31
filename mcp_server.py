"""schedule-app ローカル MCP サーバー

Claude（Claude Code / Desktop）から、このアプリのスケジュール・実績データを
ツールとして参照・登録できるようにするための MCP サーバー。

- 接続方式: stdio（ローカル・認証なし）
- データアクセス: Django ORM を直接利用（同じ DATABASE_URL を参照）

注意:
    FastMCP はツールを async イベントループ上で実行するため、Django の同期 ORM を
    そのまま呼ぶと SynchronousOnlyOperation になる。各ツールは同期処理を
    sync_to_async でワーカースレッドに逃がして実行する。

起動:
    .venv\\Scripts\\python.exe mcp_server.py
"""
import os

import django

# Django の初期化（モデルを import する前に必ず実行する）
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

import datetime

from asgiref.sync import sync_to_async
from mcp.server.fastmcp import FastMCP

from master.models import Member, Project, Task
from schedule.models import Schedule
from actual.models import Actual

mcp = FastMCP('schedule-app')


# ── ヘルパー ──────────────────────────────────────────────────────────────
def _parse_date(value: str) -> datetime.date:
    """'YYYY-MM-DD' を date に変換する。不正な場合は ValueError。"""
    return datetime.date.fromisoformat(value)


# ── 読み取り系ツール ────────────────────────────────────────────────────────
@mcp.tool()
async def list_members() -> list[dict]:
    """全メンバーの一覧を取得する。"""
    def _run():
        return [
            {'id': m.id, 'name': m.name, 'unit_price': m.unit_price}
            for m in Member.objects.all().order_by('name')
        ]
    return await sync_to_async(_run, thread_sensitive=True)()


@mcp.tool()
async def list_projects(display_status: str = '') -> list[dict]:
    """プロジェクト一覧を取得する。

    display_status を指定すると、その表示ステータス
    （hidden / normal / favorite / other）で絞り込む。
    """
    def _run():
        qs = Project.objects.all().order_by('name')
        if display_status:
            qs = qs.filter(display_status=display_status)
        return [
            {
                'id': p.id,
                'name': p.name,
                'delivery_date': p.delivery_date.isoformat() if p.delivery_date else None,
                'amount': p.amount,
                'display_status': p.display_status,
            }
            for p in qs
        ]
    return await sync_to_async(_run, thread_sensitive=True)()


@mcp.tool()
async def list_tasks(project_name: str = '') -> list[dict]:
    """作業（タスク）一覧を取得する。

    project_name を指定するとそのプロジェクトの作業のみに絞り込む。
    実績登録（register_actual）で使う task_id はこのツールで確認する。
    """
    def _run():
        qs = Task.objects.select_related('project').order_by('project__name', 'name')
        if project_name:
            qs = qs.filter(project__name=project_name)
        return [
            {
                'id': t.id,
                'project': t.project.name,
                'name': t.name,
                'phase': t.phase,
                'planned_hours': t.planned_hours,
                'progress': t.progress,
            }
            for t in qs
        ]
    return await sync_to_async(_run, thread_sensitive=True)()


@mcp.tool()
async def list_schedules(start_date: str, end_date: str = '', member_name: str = '') -> list[dict]:
    """指定日以降の予定（スケジュール）を取得する。

    - start_date: この日以降（YYYY-MM-DD）
    - end_date:   この日以前まで（省略時は上限なし）
    - member_name: 指定するとそのメンバーのみに絞り込む

    インポート用 CSV の作成などに利用する。
    """
    def _run():
        qs = (Schedule.objects
              .select_related('member', 'task', 'task__project')
              .filter(date__gte=_parse_date(start_date))
              .order_by('date', 'member__name'))
        if end_date:
            qs = qs.filter(date__lte=_parse_date(end_date))
        if member_name:
            qs = qs.filter(member__name=member_name)
        return [
            {
                'id': s.id,
                'date': s.date.isoformat(),
                'member': s.member.name,
                'project': s.task.project.name,
                'task': s.task.name,
                'task_id': s.task_id,
                'hours': s.hours,
                'start_slot': s.start_slot,
            }
            for s in qs
        ]
    return await sync_to_async(_run, thread_sensitive=True)()


@mcp.tool()
async def list_actuals(start_date: str, end_date: str = '', member_name: str = '') -> list[dict]:
    """指定日以降の実績を取得する。

    引数は list_schedules と同じ。
    """
    def _run():
        qs = (Actual.objects
              .select_related('member', 'task', 'task__project')
              .filter(date__gte=_parse_date(start_date))
              .order_by('date', 'member__name'))
        if end_date:
            qs = qs.filter(date__lte=_parse_date(end_date))
        if member_name:
            qs = qs.filter(member__name=member_name)
        return [
            {
                'id': a.id,
                'date': a.date.isoformat(),
                'member': a.member.name,
                'project': a.task.project.name,
                'task': a.task.name,
                'task_id': a.task_id,
                'hours': a.hours,
            }
            for a in qs
        ]
    return await sync_to_async(_run, thread_sensitive=True)()


# ── 書き込み系ツール ────────────────────────────────────────────────────────
@mcp.tool()
async def register_actual(member_name: str, task_id: int, work_date: str, hours: int) -> dict:
    """実績を1件登録（または更新）する。

    - member_name: メンバー名（list_members で確認）
    - task_id:     作業ID（list_tasks で確認）
    - work_date:   実績日（YYYY-MM-DD）
    - hours:       実績時間（1以上の整数）

    (member, task, date) が既に存在する場合は hours を上書きする
    （重複登録によるエラーを避けるため）。
    """
    def _run():
        if hours < 1:
            raise ValueError('hours は1以上の整数で指定してください。')

        try:
            member = Member.objects.get(name=member_name)
        except Member.DoesNotExist:
            raise ValueError(f'メンバー "{member_name}" は登録されていません。')

        try:
            task = Task.objects.get(id=task_id)
        except Task.DoesNotExist:
            raise ValueError(f'task_id {task_id} の作業が見つかりません。')

        actual, created = Actual.objects.update_or_create(
            member=member,
            task=task,
            date=_parse_date(work_date),
            defaults={'hours': hours},
        )
        return {
            'id': actual.id,
            'status': 'created' if created else 'updated',
            'member': member.name,
            'project': task.project.name,
            'task': task.name,
            'date': actual.date.isoformat(),
            'hours': actual.hours,
        }
    return await sync_to_async(_run, thread_sensitive=True)()


if __name__ == '__main__':
    # 既定は stdio 接続で起動
    mcp.run()
