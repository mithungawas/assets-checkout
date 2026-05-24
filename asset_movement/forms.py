from django import forms


class CheckoutForm(forms.Form):
    asset_barcode = forms.CharField(
        max_length=128,
        label="Asset Barcode",
        widget=forms.TextInput(attrs={"autocomplete": "off", "autofocus": "autofocus"}),
    )
    user_barcode = forms.CharField(
        max_length=128,
        label="Patron Barcode / Card Number",
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )


class CheckinForm(forms.Form):
    asset_barcode = forms.CharField(
        max_length=128,
        label="Asset Barcode",
        widget=forms.TextInput(attrs={"autocomplete": "off", "autofocus": "autofocus"}),
    )


class BarcodeLookupForm(forms.Form):
    barcode = forms.CharField(
        max_length=128,
        label="Scan ID / Barcode",
        widget=forms.TextInput(
            attrs={
                "autocomplete": "off",
                "autofocus": "autofocus",
                "placeholder": "Scan or type the ID here",
            }
        ),
    )


class ReportFilterForm(forms.Form):
    start_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    end_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    action = forms.ChoiceField(
        required=False,
        choices=(
            ("", "All actions"),
            ("checkout", "Checkout"),
            ("checkin", "Check-in"),
        ),
    )
    search = forms.CharField(required=False, label="Search")
