<#macro registrationLayout bodyClass="" displayInfo=false displayMessage=true displayRequiredFields=false>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>NIRA Cancellation Services Portal</title>
  <link rel="icon" href="${url.resourcesPath}/img/nira-logo.png">
  <#if properties.styles?has_content>
    <#list properties.styles?split(' ') as style><link href="${url.resourcesPath}/${style}" rel="stylesheet" /></#list>
  </#if>
</head>
<body>
  <header class="bar">
    <img class="logo" src="${url.resourcesPath}/img/nira-logo.png" alt="NIRA">
    <span class="title">NIRA Cancellation Services Portal</span>
  </header>
  <main class="stage">
    <div class="art" aria-hidden="true"><img src="${url.resourcesPath}/img/fingerprint.png" alt=""></div>
    <section class="panel">
      <#if displayMessage && message?has_content && (message.type != 'warning' || !isAppInitiatedAction??)>
        <div class="msg ${message.type}" role="alert">${kcSanitize(message.summary)?no_esc}</div>
      </#if>
      <#nested "form">
      <#if displayInfo><div class="info"><#nested "info"></div></#if>
    </section>
  </main>
</body>
</html>
</#macro>
