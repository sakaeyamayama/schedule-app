from django.views.generic import TemplateView, CreateView, UpdateView, DeleteView
from django.views import View
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.contrib import messages
from .models import Member, Project, Task


class MemberIndexView(TemplateView):
    """ユーザー（メンバー）管理画面"""
    template_name = 'master/member_index.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['members'] = Member.objects.all()
        return ctx


class ProjectIndexView(TemplateView):
    """プロジェクト管理画面（上段: プロジェクト一覧 / 下段: 選択中プロジェクトのタスク一覧）"""
    template_name = 'master/project_index.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['projects'] = Project.objects.all().order_by('name')
        ctx['tasks'] = Task.objects.select_related('project').order_by('project__name', 'name')
        return ctx


class ProjectStatusUpdateView(View):
    """プロジェクトの表示ステータスを更新（AJAX）"""
    def post(self, request, pk):
        project = get_object_or_404(Project, pk=pk)
        status = request.POST.get('display_status')
        valid = {c[0] for c in Project.DISPLAY_STATUS_CHOICES}
        if status not in valid:
            return JsonResponse({'error': 'invalid'}, status=400)
        project.display_status = status
        project.save(update_fields=['display_status'])
        return JsonResponse({'pk': project.pk, 'display_status': project.display_status})


class MemberCreateView(CreateView):
    model = Member
    fields = ['name', 'unit_price']
    template_name = 'master/member_form.html'
    success_url = reverse_lazy('master:member_index')

    def form_valid(self, form):
        messages.success(self.request, 'メンバーを登録しました。')
        return super().form_valid(form)


class MemberUpdateView(UpdateView):
    model = Member
    fields = ['name', 'unit_price']
    template_name = 'master/member_form.html'
    success_url = reverse_lazy('master:member_index')

    def form_valid(self, form):
        messages.success(self.request, 'メンバーを更新しました。')
        return super().form_valid(form)


class MemberDeleteView(DeleteView):
    model = Member
    template_name = 'master/confirm_delete.html'
    success_url = reverse_lazy('master:member_index')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['cancel_url'] = reverse_lazy('master:member_index')
        return ctx

    def form_valid(self, form):
        messages.success(self.request, 'メンバーを削除しました。')
        return super().form_valid(form)


class ProjectCreateView(CreateView):
    model = Project
    fields = ['name', 'color', 'delivery_date', 'amount']
    template_name = 'master/project_form.html'
    success_url = reverse_lazy('master:project_index')

    def form_valid(self, form):
        messages.success(self.request, 'プロジェクトを登録しました。')
        return super().form_valid(form)


class ProjectUpdateView(UpdateView):
    model = Project
    fields = ['name', 'color', 'delivery_date', 'amount']
    template_name = 'master/project_form.html'
    success_url = reverse_lazy('master:project_index')

    def form_valid(self, form):
        messages.success(self.request, 'プロジェクトを更新しました。')
        return super().form_valid(form)


class ProjectDeleteView(DeleteView):
    model = Project
    template_name = 'master/confirm_delete.html'
    success_url = reverse_lazy('master:project_index')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['cancel_url'] = reverse_lazy('master:project_index')
        return ctx

    def form_valid(self, form):
        messages.success(self.request, 'プロジェクトを削除しました。')
        return super().form_valid(form)


class TaskCreateView(CreateView):
    model = Task
    fields = ['project', 'name', 'planned_hours', 'phase']
    template_name = 'master/task_form.html'
    success_url = reverse_lazy('master:project_index')

    def form_valid(self, form):
        messages.success(self.request, '作業を登録しました。')
        return super().form_valid(form)


class TaskUpdateView(UpdateView):
    model = Task
    fields = ['project', 'name', 'planned_hours', 'phase']
    template_name = 'master/task_form.html'
    success_url = reverse_lazy('master:project_index')

    def form_valid(self, form):
        messages.success(self.request, '作業を更新しました。')
        return super().form_valid(form)


class TaskDeleteView(DeleteView):
    model = Task
    template_name = 'master/confirm_delete.html'
    success_url = reverse_lazy('master:project_index')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['cancel_url'] = reverse_lazy('master:project_index')
        return ctx

    def form_valid(self, form):
        messages.success(self.request, '作業を削除しました。')
        return super().form_valid(form)
