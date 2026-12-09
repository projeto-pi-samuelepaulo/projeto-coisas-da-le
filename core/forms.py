from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Roupa


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": (
            "Por favor, entre com um nome de usuário e senha corretos. "
            "Ambos os campos diferenciam maiúsculas de minúsculas."
        ),
        "inactive": "Esta conta está inativa.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update({
            "class": "form-input",
            "autocomplete": "username",
            "placeholder": "Seu nome de usuário",
        })
        self.fields["password"].widget.attrs.update({
            "class": "form-input",
            "autocomplete": "current-password",
            "placeholder": "Sua senha",
        })


class CadastroForm(UserCreationForm):

    email = forms.EmailField(
        required=True,
        label="E-mail"
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["first_name"].required = True
        self.fields["username"].error_messages["required"] = "Informe um nome de usuário."
        self.fields["first_name"].error_messages["required"] = "Informe seu nome."
        self.fields["email"].error_messages["required"] = "Informe seu e-mail."
        self.fields["password1"].error_messages["required"] = "Crie uma senha."
        self.fields["password2"].error_messages["required"] = "Confirme sua senha."

        for field in self.fields.values():
            field.widget.attrs["class"] = "form-input"

    class Meta:
        model = User

        fields = (
            "username",
            "first_name",
            "email",
            "password1",
            "password2"
        )

        labels = {
            "username": "Nome de usuário",
            "first_name": "Seu nome"
        }

        help_texts = {
            "username": "",
            "password1": "",
            "password2": ""
        }

    def clean_first_name(self):
        nome = self.cleaned_data["first_name"].strip()
        if not nome:
            raise forms.ValidationError("Informe seu nome.")
        return nome

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class RoupaForm(forms.ModelForm):
    class Meta:
        model = Roupa
        fields = (
            "nome",
            "descricao",
            "tamanho",
            "categoria",
            "preco",
            "estoque",
            "imagem",
            "ativa",
        )
        labels = {
            "nome": "Nome do produto",
            "descricao": "Descrição",
            "tamanho": "Tamanho",
            "categoria": "Categoria",
            "preco": "Preço",
            "estoque": "Estoque",
            "imagem": "Imagem do produto",
            "ativa": "Produto ativo",
        }
        widgets = {
            "descricao": forms.Textarea(attrs={"rows": 4}),
            "imagem": forms.ClearableFileInput(attrs={"accept": "image/*"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            field.widget.attrs["class"] = "form-input"

    def clean_nome(self):
        return self._clean_text_field("nome")

    def clean_tamanho(self):
        return self._clean_text_field("tamanho")

    def clean_categoria(self):
        return self._clean_text_field("categoria")

    def _clean_text_field(self, field_name):
        value = self.cleaned_data[field_name].strip()
        if not value:
            raise forms.ValidationError("Este campo não pode ficar vazio.")
        return value

    def clean_imagem(self):
        imagem = self.cleaned_data.get("imagem")
        if imagem and hasattr(imagem, "size"):
            if imagem.size > 5 * 1024 * 1024:
                raise forms.ValidationError("A imagem não pode ter mais de 5 MB.")
            content_type = getattr(imagem, "content_type", "")
            if content_type and not content_type.startswith("image/"):
                raise forms.ValidationError("Envie um arquivo de imagem válido.")
        return imagem


class QuantidadeCarrinhoForm(forms.Form):
    quantidade = forms.IntegerField(min_value=0)


class CompraForm(forms.Form):
    FORMA_PAGAMENTO_CHOICES = (
        ("Pix", "Pix"),
        ("Cartão na entrega", "Cartão na entrega"),
        ("Dinheiro na entrega", "Dinheiro na entrega"),
    )

    nome_entrega = forms.CharField(
        max_length=120,
        label="Nome completo",
        widget=forms.TextInput(
            attrs={"class": "form-input"}
        )
    )

    telefone = forms.CharField(
        max_length=25,
        label="Telefone",
        widget=forms.TextInput(
            attrs={"class": "form-input"}
        )
    )

    endereco_entrega = forms.CharField(
        label="Endereço para entrega",
        widget=forms.Textarea(
            attrs={
                "class": "form-input",
                "rows": 3
            }
        )
    )

    forma_pagamento = forms.ChoiceField(
        choices=FORMA_PAGAMENTO_CHOICES,
        label="Forma de pagamento",
        widget=forms.Select(attrs={"class": "form-input"}),
        required=False,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nome_entrega"].widget.attrs.update({
            "autocomplete": "name",
            "placeholder": "Nome de quem receberá o pedido",
        })
        self.fields["telefone"].widget.attrs.update({
            "autocomplete": "tel",
            "placeholder": "(85) 99999-9999",
            "inputmode": "tel",
        })
        self.fields["endereco_entrega"].widget.attrs.update({
            "autocomplete": "street-address",
            "placeholder": "Rua, número, bairro e complemento",
        })

    def clean_nome_entrega(self):
        nome = self.cleaned_data["nome_entrega"].strip()
        if not nome:
            raise forms.ValidationError("Informe o nome para entrega.")
        return nome

    def clean_telefone(self):
        telefone = self.cleaned_data["telefone"].strip()
        digitos = "".join(caractere for caractere in telefone if caractere.isdigit())
        if len(digitos) < 8:
            raise forms.ValidationError("Informe um telefone válido.")
        return telefone

    def clean_endereco_entrega(self):
        endereco = self.cleaned_data["endereco_entrega"].strip()
        if len(endereco) < 5:
            raise forms.ValidationError("Informe um endereço completo.")
        return endereco

    def clean_forma_pagamento(self):
        return self.cleaned_data.get("forma_pagamento") or "Pix"
