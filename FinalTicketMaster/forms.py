from django import forms

class emailForm(forms.Form):
    email = forms.EmailField()
