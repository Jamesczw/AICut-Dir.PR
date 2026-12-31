$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$data=ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd())
[Windows.Forms.Application]::EnableVisualStyles()
$form=New-Object Windows.Forms.Form
$form.Text='AiDir.Cut studioPR · 系统输入'
$form.StartPosition='CenterScreen'
$form.Font=New-Object Drawing.Font('Microsoft YaHei UI',11)
$form.ClientSize=New-Object Drawing.Size(540,280)
$form.MinimumSize=New-Object Drawing.Size(360,200)
$box=New-Object Windows.Forms.TextBox
$box.Multiline=[bool]$data.multi
$box.AcceptsReturn=$true
$box.ImeMode='On'
$box.SetBounds(14,14,512,204)
$box.Anchor='Top,Bottom,Left,Right'
if($box.Multiline){$box.ScrollBars='Vertical'}
if($data.limit -gt 0){$box.MaxLength=$data.limit}
$box.Text=([string]$data.value).Replace("`n","`r`n")
$form.Controls.Add($box)
foreach($label in @('取消','确认写回')){
 $button=New-Object Windows.Forms.Button
 $button.Text=$label
 $button.Anchor='Bottom,Right'
 if($label -eq '取消'){$button.SetBounds(306,230,100,36);$button.DialogResult='Cancel';$form.CancelButton=$button}
 else{$button.SetBounds(416,230,110,36);$button.DialogResult='OK'}
 $form.Controls.Add($button)
}
$form.Add_Shown({$form.TopMost=$true;$form.Activate();[void]$box.Focus();$box.SelectionStart=$box.TextLength;$form.TopMost=$false})
$answer=@{}
if($form.ShowDialog() -eq 'OK'){$answer.value=$box.Text.Replace("`r","")}
$form.Dispose()
[Console]::Write((ConvertTo-Json -InputObject $answer -Compress))
