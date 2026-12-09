from decimal import Decimal
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from .forms import (
    CadastroForm,
    CompraForm,
    LoginForm,
    QuantidadeCarrinhoForm,
    RoupaForm,
)
from .models import ItemPedido, Pedido, Roupa


class ClienteLoginView(LoginView):
    template_name = "registration/login.html"
    authentication_form = LoginForm

    def form_valid(self, form):
        messages.success(self.request, "Login realizado com sucesso.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(
            self.request,
            "Não foi possível entrar. Verifique usuário e senha.",
        )
        return super().form_invalid(form)


class EstoqueIndisponivel(Exception):
    pass


def _get_cart_session(request):
    carrinho_original = request.session.get("carrinho", {})
    carrinho = {}

    if isinstance(carrinho_original, dict):
        for produto_id, quantidade in carrinho_original.items():
            try:
                produto_id = int(produto_id)
                quantidade = int(quantidade)
            except (TypeError, ValueError):
                continue

            if produto_id > 0 and quantidade > 0:
                carrinho[str(produto_id)] = quantidade

    if carrinho != carrinho_original:
        request.session["carrinho"] = carrinho

    return carrinho


def _get_cart_items(request, lock=False):
    carrinho = _get_cart_session(request)
    if not carrinho:
        return []

    produtos_query = Roupa.objects.filter(
        pk__in=[int(produto_id) for produto_id in carrinho]
    )
    if lock:
        produtos_query = produtos_query.select_for_update()

    produtos = {
        str(produto.pk): produto
        for produto in produtos_query
    }

    produtos_removidos = set(carrinho) - set(produtos)
    if produtos_removidos:
        for produto_id in produtos_removidos:
            carrinho.pop(produto_id, None)
        request.session["carrinho"] = carrinho
        messages.warning(
            request,
            "Um ou mais produtos removidos da loja foram retirados do carrinho.",
        )

    return [
        {
            "produto": produtos[produto_id],
            "quantidade": quantidade,
            "subtotal": produtos[produto_id].preco * quantidade,
            "disponivel": (
                produtos[produto_id].ativa
                and quantidade <= produtos[produto_id].estoque
            ),
            "pode_atualizar": (
                produtos[produto_id].ativa
                and produtos[produto_id].estoque > 0
            ),
        }
        for produto_id, quantidade in carrinho.items()
    ]


def _cart_total(itens):
    return sum(
        (item["subtotal"] for item in itens),
        Decimal("0.00"),
    )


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
    if request.method == "POST":
        messages.error(
            request,
            "Não foi possível concluir o cadastro.",
        )

    return render(request, "registration/signup.html", {"form": form})


@require_POST
def sair(request):
    logout(request)
    messages.success(request, "Você saiu da sua conta.")
    return redirect("core:home")


def home(request):
    produtos = Roupa.objects.filter(ativa=True).order_by("-criada_em")[:3]
    return render(request, "index.html", {"produtos": produtos})


def colecoes(request):
    categoria = request.GET.get("categoria", "").strip()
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
        "categoria_atual": categoria,
    })


def novidades(request):
    produtos = Roupa.objects.filter(ativa=True).order_by("-criada_em")[:6]
    return render(request, "novidades.html", {"produtos": produtos})


def contato(request):
    return render(request, "contato.html")


def produto(request, produto_id):
    item = get_object_or_404(Roupa, pk=produto_id, ativa=True)
    return render(request, "product.html", {"produto": item})


@permission_required("core.view_roupa", raise_exception=True)
def produtos_admin(request):
    produtos = Roupa.objects.all()
    return render(
        request,
        "produtos/admin_lista.html",
        {"produtos": produtos},
    )


@permission_required("core.add_roupa", raise_exception=True)
def produto_criar(request):
    form = RoupaForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Produto cadastrado com sucesso.")
        return redirect("core:produtos_admin")

    return render(
        request,
        "produtos/admin_form.html",
        {"form": form, "titulo": "Cadastrar produto"},
    )


@permission_required("core.change_roupa", raise_exception=True)
def produto_editar(request, produto_id):
    roupa = get_object_or_404(Roupa, pk=produto_id)
    form = RoupaForm(
        request.POST or None,
        request.FILES or None,
        instance=roupa,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Produto atualizado com sucesso.")
        return redirect("core:produtos_admin")

    return render(
        request,
        "produtos/admin_form.html",
        {"form": form, "titulo": "Editar produto"},
    )


@permission_required("core.delete_roupa", raise_exception=True)
def produto_excluir(request, produto_id):
    roupa = get_object_or_404(Roupa, pk=produto_id)
    if request.method == "POST":
        nome = roupa.nome
        try:
            roupa.delete()
        except ProtectedError:
            messages.error(
                request,
                f'O produto "{nome}" não pode ser excluído porque possui pedidos vinculados.',
            )
        else:
            messages.success(request, f'O produto "{nome}" foi excluído.')
        return redirect("core:produtos_admin")

    return render(
        request,
        "produtos/admin_confirmar_exclusao.html",
        {"produto": roupa},
    )


def _carrinho_session(request):
    carrinho = request.session.get("carrinho", {})
    if not isinstance(carrinho, dict):
        messages.error(request, "O carrinho estava inválido e foi esvaziado.")
        request.session["carrinho"] = {}
        return {}

    normalizado = {}
    for produto_id, quantidade in carrinho.items():
        try:
            produto_id = int(produto_id)
            quantidade = int(quantidade)
        except (TypeError, ValueError):
            continue
        if produto_id > 0 and quantidade > 0:
            normalizado[str(produto_id)] = quantidade

    if normalizado != carrinho:
        request.session["carrinho"] = normalizado
    return normalizado


def _itens_carrinho(request):
    carrinho = _carrinho_session(request)
    ids = [int(produto_id) for produto_id in carrinho]
    produtos = Roupa.objects.in_bulk(ids)
    produtos_removidos = set(ids) - set(produtos)
    if produtos_removidos:
        for produto_id in produtos_removidos:
            carrinho.pop(str(produto_id), None)
        request.session["carrinho"] = carrinho
        messages.warning(
            request,
            "Um produto removido da loja foi excluído do carrinho.",
        )

    itens = []
    total = Decimal("0.00")
    for produto_id, quantidade in carrinho.items():
        produto_obj = produtos.get(int(produto_id))
        if produto_obj is None:
            continue
        subtotal = produto_obj.preco * quantidade
        disponivel = (
            produto_obj.ativa
            and produto_obj.estoque > 0
            and quantidade <= produto_obj.estoque
        )
        itens.append({
            "produto": produto_obj,
            "quantidade": quantidade,
            "subtotal": subtotal,
            "disponivel": disponivel,
        })
        total += subtotal

    return itens, total


@require_POST
def adicionar_carrinho(request, produto_id):
    produto_obj = get_object_or_404(
        Roupa,
        pk=produto_id,
        ativa=True,
    )
    carrinho = _carrinho_session(request)
    chave = str(produto_obj.pk)
    quantidade_atual = carrinho.get(chave, 0)

    if produto_obj.estoque < 1:
        messages.error(request, "Este produto está sem estoque.")
    elif quantidade_atual >= produto_obj.estoque:
        messages.error(request, "A quantidade solicitada excede o estoque.")
    else:
        carrinho[chave] = quantidade_atual + 1
        request.session["carrinho"] = carrinho
        messages.success(
            request,
            f"{produto_obj.nome} foi adicionado ao carrinho.",
        )

    origem = request.META.get("HTTP_REFERER")
    if url_has_allowed_host_and_scheme(
        origem,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(origem)

    return redirect("core:carrinho")


def carrinho(request):
    itens, total = _itens_carrinho(request)
    return render(request, "carrinho.html", {
        "itens": itens,
        "total": total,
        "pode_finalizar": bool(itens) and all(
            item["disponivel"] for item in itens
        ),
    })


@require_POST
def atualizar_carrinho(request, produto_id):
    carrinho_atual = _carrinho_session(request)
    chave = str(produto_id)
    form = QuantidadeCarrinhoForm(request.POST)

    if not form.is_valid():
        messages.error(request, "Informe uma quantidade válida.")
        return redirect("core:carrinho")

    quantidade = form.cleaned_data["quantidade"]
    if chave not in carrinho_atual:
        messages.error(request, "Este produto não está no carrinho.")
        return redirect("core:carrinho")

    if quantidade == 0:
        carrinho_atual.pop(chave, None)
        request.session["carrinho"] = carrinho_atual
        messages.success(request, "O produto foi removido do carrinho.")
        return redirect("core:carrinho")

    produto_obj = get_object_or_404(Roupa, pk=produto_id, ativa=True)
    if quantidade > produto_obj.estoque:
        messages.error(
            request,
            f"Há somente {produto_obj.estoque} unidade(s) em estoque.",
        )
    else:
        carrinho_atual[chave] = quantidade
        request.session["carrinho"] = carrinho_atual
        messages.success(request, "Quantidade atualizada.")

    return redirect("core:carrinho")


@require_POST
def remover_carrinho(request, produto_id):
    carrinho_atual = _carrinho_session(request)
    carrinho_atual.pop(str(produto_id), None)
    request.session["carrinho"] = carrinho_atual
    messages.success(request, "O produto foi removido do carrinho.")
    return redirect("core:carrinho")


@login_required
def pagamento(request):
    itens, total = _itens_carrinho(request)
    if not itens:
        messages.info(
            request,
            "Adicione pelo menos um produto antes de finalizar a compra.",
        )
        return redirect("core:colecoes")

    if any(not item["disponivel"] for item in itens):
        messages.error(
            request,
            "Revise a disponibilidade e a quantidade dos produtos no carrinho.",
        )
        return redirect("core:carrinho")

    form = CompraForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        pedido = None
        try:
            with transaction.atomic():
                pedido = Pedido.objects.create(
                    cliente=request.user,
                    nome_entrega=form.cleaned_data["nome_entrega"],
                    telefone=form.cleaned_data["telefone"],
                    endereco_entrega=form.cleaned_data["endereco_entrega"],
                    status="confirmado",
                )

                for linha in itens:
                    try:
                        produto_obj = Roupa.objects.get(pk=linha["produto"].pk)
                    except Roupa.DoesNotExist:
                        raise ValidationError(
                            "Um produto do carrinho não está mais disponível."
                        )
                    quantidade = linha["quantidade"]
                    estoque_atualizado = Roupa.objects.filter(
                        pk=produto_obj.pk,
                        ativa=True,
                        estoque__gte=quantidade,
                    ).update(estoque=F("estoque") - quantidade)

                    if not estoque_atualizado:
                        raise ValidationError(
                            f"O estoque de {produto_obj.nome} mudou. "
                            "Revise o carrinho antes de confirmar."
                        )

                    ItemPedido.objects.create(
                        pedido=pedido,
                        roupa=produto_obj,
                        quantidade=quantidade,
                        preco_unitario=produto_obj.preco,
                    )
        except ValidationError as erro:
            messages.error(request, " ".join(erro.messages))
            return redirect("core:carrinho")

        request.session["carrinho"] = {}
        request.session["ultimo_pedido_id"] = pedido.pk
        request.session["ultimo_pedido"] = {
            "id": pedido.pk,
            "forma_pagamento": form.cleaned_data.get("forma_pagamento", ""),
        }
        messages.success(request, "Seu pedido foi registrado com sucesso.")
        return redirect("core:pedido_confirmado")

    return render(request, "pagamento.html", {
        "form": form,
        "total": total,
        "itens": itens,
    })


@login_required
def pedido_confirmado(request, pedido_id=None):
    pedido_id = pedido_id or request.session.get("ultimo_pedido_id")
    if not pedido_id:
        return redirect("core:home")

    try:
        pedido = Pedido.objects.prefetch_related("itens__roupa").get(
            pk=pedido_id,
            cliente=request.user,
        )
    except Pedido.DoesNotExist:
        return redirect("core:carrinho")
    ultimo_pedido = request.session.get("ultimo_pedido", {})
    forma_pagamento = ""
    if isinstance(ultimo_pedido, dict) and ultimo_pedido.get("id") == pedido.pk:
        forma_pagamento = ultimo_pedido.get("forma_pagamento", "")

    return render(
        request,
        "pedido_confirmado.html",
        {
            "pedido": pedido,
            "forma_pagamento": forma_pagamento,
        },
    )


def erro404(request, exception):
    return render(request, "404.html", status=404)


def erro500(request):
    return render(request, "500.html", status=500)
