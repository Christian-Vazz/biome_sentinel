from django.shortcuts import render

def dashboard_view(request):
    """
    Renderiza a página principal do Dashboard.
    """
    return render(request, 'dashboard.html')

def analysis_view(request):
    """
    Renderiza a página de Análise de dados.
    """
    return render(request, 'analysis.html')
