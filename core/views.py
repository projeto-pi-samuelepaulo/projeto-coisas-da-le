from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CadastroForm, CompraForm
from .models import Roupa


class ClienteLoginView(LoginView):
    template_name = "registration/login.html"
    authentication_form = AuthenticationForm


def cadastro(request):
    if request.user.is_authenticated:
        return redirect("core:home")

    form = CadastroForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        login(request, usuario)

        messages.success(
            request,
            f"Bem-vinda, {usuario.first_name}! Seu cadastro foi concluído."
        )

        return redirect("core:home")

    return render(
        request,
        "registration/signup.html",
        {"form": form}
    )


def home(request):
    produtos = Roupa.objects.filter(ativa=True)[:3]
    return render(
        request,
        "index.html",
        {"produtos": produtos}
    )


def colecoes(request):
    categoria = request.GET.get("categoria", "")

    produtos = Roupa.objects.filter(ativa=True)

    if categoria:
        produtos = produtos.filter(categoria=categoria)

    categorias = (
        Roupa.objects.filter(ativa=True)
        .order_by("categoria")
        .values_list("categoria", flat=True)
        .distinct()
    )

    return render(request, "colecoes.html", {
        "produtos": produtos,
        "categorias": categorias,
        "categoria_atual": categoria
    })


def novidades(request):
    produtos = Roupa.objects.filter(ativa=True).order_by("-criada_em")[:6]
    return render(
        request,
        "novidades.html",
        {"produtos": produtos}
    )


def contato(request):
    return render(request, "contato.html")


def produto(request, produto_id):
    item = get_object_or_404(Roupa, pk=produto_id, ativa=True)
    return render(
        request,
        "product.html",
        {"produto": item}
    )



def adicionar_carrinho(request, produto_id):

    if request.method == "POST":
        item = get_object_or_404(Roupa, pk=produto_id, ativa=True)

        if item.disponivel:
            carrinho = request.session.get("carrinho", {})

            chave = str(produto_id)

            carrinho[chave] = carrinho.get(chave, 0) + 1

            request.session["carrinho"] = carrinho

            messages.success(
                request,
                f"{item.nome} foi adicionado ao carrinho."
            )
        else:
            messages.error(request, "Este produto está indisponível.")

    return redirect(
        request.META.get("HTTP_REFERER", "core:colecoes")
    )



def carrinho(request):

    dados = []

    carrinho_atual = request.session.get("carrinho", {})

    total = Decimal("0.00")

    ids = []
    quantidades = {}
    for produto_id, quantidade in carrinho_atual.items():
        try:
            produto_id = int(produto_id)
            quantidade = int(quantidade)
        except (TypeError, ValueError):
            continue
        if produto_id > 0 and quantidade > 0:
            ids.append(produto_id)
            quantidades[produto_id] = quantidade

    produtos = Roupa.objects.filter(ativa=True).in_bulk(ids)
    for produto_id in ids:
        item = produtos.get(produto_id)
        if item is None:
            continue

        quantidade = quantidades[produto_id]
        subtotal = item.preco * quantidade
        dados.append({
            "produto": item,
            "quantidade": quantidade,
            "subtotal": subtotal
        })
        total += subtotal

    return render(request, "carrinho.html", {
        "itens": dados,
        "total": total
    })



def atualizar_carrinho(request, produto_id):

    if request.method == "POST":

        carrinho_atual = request.session.get("carrinho", {})

        quantidade = int(request.POST.get("quantidade", 1))

        if quantidade <= 0:
            carrinho_atual.pop(str(produto_id), None)
        else:
            carrinho_atual[str(produto_id)] = min(quantidade, 20)

        request.session["carrinho"] = carrinho_atual

    return redirect("core:carrinho")



def remover_carrinho(request, produto_id):

    if request.method == "POST":

        carrinho_atual = request.session.get("carrinho", {})

        carrinho_atual.pop(str(produto_id), None)

        request.session["carrinho"] = carrinho_atual

    return redirect("core:carrinho")



def pagamento(request):

    carrinho_atual = request.session.get("carrinho", {})

    if not carrinho_atual:
        messages.info(
            request,
            "Adicione pelo menos um produto antes de finalizar a compra."
        )
        return redirect("core:colecoes")

    ids = []
    quantidades = {}
    for produto_id, quantidade in carrinho_atual.items():
        try:
            produto_id = int(produto_id)
            quantidade = int(quantidade)
        except (TypeError, ValueError):
            continue
        if produto_id > 0 and quantidade > 0:
            ids.append(produto_id)
            quantidades[produto_id] = quantidade

    produtos = Roupa.objects.filter(ativa=True).in_bulk(ids)
    if len(produtos) != len(set(ids)):
        messages.error(
            request,
            "Um produto do carrinho está inativo ou não está mais disponível."
        )
        return redirect("core:carrinho")

    total = sum(
        (
            produtos[produto_id].preco * quantidades[produto_id]
            for produto_id in ids
            if produto_id in produtos
        ),
        Decimal("0.00")
    )

    form = CompraForm(request.POST or None)

    if request.method == "POST" and form.is_valid():

        pedido = {
            "nome": form.cleaned_data["nome_entrega"],
            "telefone": form.cleaned_data["telefone"],
            "endereco": form.cleaned_data["endereco_entrega"],
            "pagamento": request.POST.get("forma_pagamento", "Pix"),
            "total": str(total)
        }

        request.session["ultimo_pedido"] = pedido

        request.session["carrinho"] = {}

        return redirect("core:pedido_confirmado")

    return render(request, "pagamento.html", {
        "form": form,
        "total": total
    })



def pedido_confirmado(request):

    pedido = request.session.get("ultimo_pedido")

    if not pedido:
        return redirect("core:home")

    return render(
        request,
        "pedido_confirmado.html",
        {"pedido": pedido}
    )