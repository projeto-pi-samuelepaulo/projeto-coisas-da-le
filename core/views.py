from decimal import Decimal
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import CadastroForm, CompraForm, RoupaForm
from .models import ItemPedido, Pedido, Roupa


def product_permission_required(permission):
    def decorator(view):
        permission_view = permission_required(
            permission,
            raise_exception=True,
        )(view)

        @wraps(view)
        @login_required
        def wrapped(request, *args, **kwargs):
            if not request.user.is_staff:
                raise PermissionDenied
            return permission_view(request, *args, **kwargs)

        return wrapped

    return decorator


class ClienteLoginView(LoginView):
    template_name = "registration/login.html"
    authentication_form = AuthenticationForm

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
            "Não foi possível concluir o cadastro. Confira os dados informados.",
        )

    return render(
        request,
        "registration/signup.html",
        {"form": form}
    )


@require_POST
def sair(request):
    logout(request)
    messages.success(request, "Você saiu da sua conta.")
    return redirect("core:home")


def home(request):
    return render(
        request,
        "index.html",
        {"produtos": Roupa.objects.filter(ativa=True).order_by("-criada_em")[:3]}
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
    return render(
        request,
        "novidades.html",
        {"produtos": Roupa.objects.filter(ativa=True).order_by("-criada_em")[:6]}
    )


def contato(request):
    return render(request, "contato.html")


def produto(request, produto_id):
    item = get_object_or_404(
        Roupa,
        pk=produto_id,
        ativa=True
    )

    return render(
        request,
        "product.html",
        {"produto": item}
    )


@product_permission_required("core.view_roupa")
def produtos_admin(request):
    return render(
        request,
        "produtos/admin_lista.html",
        {"produtos": Roupa.objects.all()},
    )


@product_permission_required("core.add_roupa")
@require_http_methods(["GET", "POST"])
def produto_criar(request):
    form = RoupaForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )

    if request.method == "POST" and form.is_valid():
        roupa = form.save()
        messages.success(request, f'O produto "{roupa.nome}" foi cadastrado.')
        return redirect("core:produtos_admin")

    return render(
        request,
        "produtos/admin_form.html",
        {"form": form, "titulo": "Cadastrar produto"},
    )


@product_permission_required("core.change_roupa")
@require_http_methods(["GET", "POST"])
def produto_editar(request, produto_id):
    roupa = get_object_or_404(Roupa, pk=produto_id)
    form = RoupaForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=roupa,
    )

    if request.method == "POST" and form.is_valid():
        roupa = form.save()
        messages.success(request, f'O produto "{roupa.nome}" foi atualizado.')
        return redirect("core:produtos_admin")

    return render(
        request,
        "produtos/admin_form.html",
        {"form": form, "titulo": "Editar produto", "produto": roupa},
    )


@product_permission_required("core.delete_roupa")
@require_http_methods(["GET", "POST"])
def produto_excluir(request, produto_id):
    roupa = get_object_or_404(Roupa, pk=produto_id)

    if request.method == "POST":
        nome = roupa.nome
        roupa.delete()
        messages.success(request, f'O produto "{nome}" foi excluído.')
        return redirect("core:produtos_admin")

    return render(
        request,
        "produtos/admin_confirmar_exclusao.html",
        {"produto": roupa},
    )



@require_POST
def adicionar_carrinho(request, produto_id):
    produto = get_object_or_404(Roupa, pk=produto_id, ativa=True)
    carrinho = _get_cart_session(request)
    quantidade_atual = carrinho.get(str(produto_id), 0)

    if produto.estoque < quantidade_atual + 1:
        messages.error(request, "Não há estoque disponível para essa quantidade.")
    else:
        carrinho[str(produto_id)] = quantidade_atual + 1
        request.session["carrinho"] = carrinho
        messages.success(
            request,
            f"{produto.nome} foi adicionado ao carrinho.",
        )

    return redirect(request.META.get("HTTP_REFERER", "core:colecoes"))


def carrinho(request):
    itens = _get_cart_items(request)
    return render(request, "carrinho.html", {
        "itens": itens,
        "total": _cart_total(itens),
        "carrinho_disponivel": bool(itens) and all(
            item["disponivel"] for item in itens
        ),
    })


@require_POST
def atualizar_carrinho(request, produto_id):
    carrinho = _get_cart_session(request)
    chave = str(produto_id)

    try:
        quantidade = int(request.POST.get("quantidade", ""))
    except (TypeError, ValueError):
        messages.error(request, "Informe uma quantidade válida.")
        return redirect("core:carrinho")

    if chave not in carrinho:
        messages.error(request, "Esse produto não está no carrinho.")
        return redirect("core:carrinho")

    produto = get_object_or_404(Roupa, pk=produto_id, ativa=True)
    if quantidade < 1:
        messages.error(request, "A quantidade deve ser maior que zero.")
    elif quantidade > produto.estoque:
        messages.error(
            request,
            f"Estoque insuficiente para {produto.nome}. "
            f"Disponíveis: {produto.estoque}.",
        )
    else:
        carrinho[chave] = quantidade
        request.session["carrinho"] = carrinho
        messages.success(request, "Quantidade atualizada.")

    return redirect("core:carrinho")


@require_POST
def remover_carrinho(request, produto_id):
    carrinho = _get_cart_session(request)
    carrinho.pop(str(produto_id), None)
    request.session["carrinho"] = carrinho
    return redirect("core:carrinho")



@login_required
def pagamento(request):
    itens = _get_cart_items(request)
    if not itens:
        messages.info(
            request,
            "Adicione pelo menos um produto antes de finalizar a compra.",
        )
        return redirect("core:carrinho")

    if not all(item["disponivel"] for item in itens):
        messages.error(
            request,
            "Há produtos indisponíveis ou em quantidade acima do estoque. "
            "Revise seu carrinho.",
        )
        return redirect("core:carrinho")

    form = CompraForm(
        request.POST if request.method == "POST" else None,
    )
    total = _cart_total(itens)

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                itens = _get_cart_items(request, lock=True)
                if not itens:
                    messages.error(request, "Seu carrinho está vazio.")
                    return redirect("core:carrinho")

                indisponiveis = [
                    item["produto"].nome
                    for item in itens
                    if not item["disponivel"]
                ]
                if indisponiveis:
                    nomes = ", ".join(indisponiveis)
                    messages.error(
                        request,
                        f"Estoque insuficiente ou produto indisponível: {nomes}.",
                    )
                    return redirect("core:carrinho")

                pedido = Pedido.objects.create(
                    cliente=request.user,
                    nome_entrega=form.cleaned_data["nome_entrega"],
                    telefone=form.cleaned_data["telefone"],
                    endereco_entrega=form.cleaned_data["endereco_entrega"],
                    status="confirmado",
                )

                for item in itens:
                    produto = item["produto"]
                    quantidade = item["quantidade"]
                    atualizado = Roupa.objects.filter(
                        pk=produto.pk,
                        ativa=True,
                        estoque__gte=quantidade,
                    ).update(estoque=F("estoque") - quantidade)
                    if atualizado != 1:
                        raise EstoqueIndisponivel

                    ItemPedido.objects.create(
                        pedido=pedido,
                        roupa=produto,
                        quantidade=quantidade,
                        preco_unitario=produto.preco,
                    )
        except EstoqueIndisponivel:
            messages.error(
                request,
                "O estoque mudou durante a finalização. Revise seu carrinho.",
            )
            return redirect("core:carrinho")

        request.session["ultimo_pedido_usuario_id"] = request.user.pk

        request.session["carrinho"] = {}
        request.session["ultimo_pedido"] = {
            "id": pedido.pk,
            "forma_pagamento": form.cleaned_data["forma_pagamento"],
        }
        return redirect("core:pedido_confirmado", pedido_id=pedido.pk)

    return render(request, "pagamento.html", {
        "form": form,
        "itens": itens,
        "total": total,
    })



@login_required
def pedido_confirmado(request):

    pedido = request.session.get("ultimo_pedido")

    if (
        not pedido
        or request.session.get("ultimo_pedido_usuario_id") != request.user.pk
    ):
        messages.error(
            request,
            "Você não tem permissão para visualizar este pedido.",
        )
        return redirect("core:home")

    return render(
        request,
        "pedido_confirmado.html",
        {
            "pedido": pedido,
            "forma_pagamento": forma_pagamento,
        },
    )