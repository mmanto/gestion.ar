import { Navigate } from 'react-router-dom';
import { useTemplate } from '../hooks/useTemplate';
import UrbanVoiceBilling from '../templates/urbanvoice/cobros/UrbanVoiceBilling';

/**
 * Cobros y abonos sólo existe en el tema UrbanVoice: es parte de la réplica de
 * la administración de la demo. En los demás temas la URL vuelve al escritorio.
 */
export function CobrosRoute() {
  const { templateId } = useTemplate();
  if (templateId === 'urbanvoice') return <UrbanVoiceBilling />;
  return <Navigate to="/dashboard" replace />;
}
