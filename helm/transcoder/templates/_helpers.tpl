{{- define "transcoder.name" -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "transcoder.labels" -}}
app.kubernetes.io/name: transcoder
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "transcoder.selectorLabels" -}}
app.kubernetes.io/name: transcoder
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
